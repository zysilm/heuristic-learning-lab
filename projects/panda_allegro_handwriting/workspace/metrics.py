"""Public rubric. Score the simulated contacts, never a submitted image."""

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw


WIDTH, HEIGHT = 400, 300
GLYPHS = (("新", 0, 133), ("年", 133, 267), ("好", 267, 400))


def load_target():
    with Image.open(Path(__file__).with_name("target.png")) as image:
        if image.size != (WIDTH, HEIGHT) or image.mode != "L":
            raise ValueError("target.png must be a 400 x 300 grayscale image")
        return np.array(image)


def ink_mask(points):
    """Project (world x, world y, width in mm, time in s) at 1 mm/pixel."""
    image = Image.new("L", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(image)
    last = None
    for x, y, width, t in points:
        u, v = (x + .2) * 1000, (.35 - y) * 1000
        pixel = (min(WIDTH - 1, int(np.floor(u))), min(HEIGHT - 1, int(np.floor(v))))
        start = pixel
        if last is not None:
            pu, pv, pt, prev_pixel = last
            if 0 < t - pt <= .00201 and (u - pu)**2 + (v - pv)**2 <= 25.000001:
                start = prev_pixel
        size = int(np.clip(round(width), 1, 3))
        if start == pixel:
            # Pillow's zero-length lines are one pixel irrespective of width.
            x0, y0 = (k - (size - 1) // 2 for k in pixel)
            draw.rectangle((x0, y0, x0 + size - 1, y0 + size - 1), fill=255)
        else:
            draw.line((start, pixel), fill=255, width=size)
        last = u, v, t, pixel
    return np.asarray(image) > 0


def _near(mask):
    """Disk dilation, 2 mm Euclidean tolerance. No wrapping across cells."""
    h, w = mask.shape
    padded = np.pad(mask, 2)
    result = np.zeros_like(mask)
    for i in range(5):
        for j in range(5):
            if (i - 2)**2 + (j - 2)**2 <= 4:
                result |= padded[i:i + h, j:j + w]
    return result


def validate_target(target, cells=None):
    """Require a complete sheet partition so stray marks cannot land outside scoring."""
    if not isinstance(target, np.ndarray) or target.shape != (HEIGHT, WIDTH) or target.dtype != np.uint8:
        raise ValueError("Expected a 300 × 400 uint8 target")
    if cells is None:
        cells = GLYPHS
    elif not isinstance(cells, (tuple, list)):
        raise ValueError("Expected a list of character cells")
    edge = 0
    for cell in cells:
        if not isinstance(cell, (tuple, list)) or len(cell) != 3:
            raise ValueError("Expected (character, left, right)")
        char, left, right = cell
        if (not isinstance(char, str) or not char.strip() or type(left) is not int
                or type(right) is not int or left != edge or not left < right <= WIDTH):
            raise ValueError("Character cells must be contiguous, labeled and nonempty")
        if not (target[:, left:right] < 128).any():
            raise ValueError(f"No target ink for {char}")
        edge = right
    if edge != WIDTH:
        raise ValueError("Character cells must cover the sheet")
    return cells


def _center(mask):
    """Zhang–Suen thinning on a padded cell, keeping isolated dots."""
    if not mask.any():
        return mask
    y, x = np.where(mask)
    roi = np.s_[y.min():y.max()+1, x.min():x.max()+1]
    a = np.pad(mask[roi], 1)
    core = a[1:-1, 1:-1]
    while True:
        changed = False
        for second in (False, True):
            n, ne, e, se = a[:-2, 1:-1], a[:-2, 2:], a[1:-1, 2:], a[2:, 2:]
            south, sw, w, nw = a[2:, 1:-1], a[2:, :-2], a[1:-1, :-2], a[:-2, :-2]
            ring = (n, ne, e, se, south, sw, w, nw)
            count = sum(ring)
            starts = sum(~prev & cur for prev, cur in zip((nw,) + ring[:-1], ring))
            keep = (n & w & (e | south)) if second else (e & south & (n | w))
            remove = core & (count >= 2) & (count <= 6) & (starts == 1) & ~keep
            if remove.any():
                core[remove] = False
                changed = True
        if not changed:
            result = np.zeros_like(mask)
            result[roi] = core if core.any() else mask[roi]
            return result


def compare(target, ink, cells=None):
    """Per-cell match. Every ink pixel counts, including stray marks in margins."""
    glyphs = []
    for char, left, right in validate_target(target, cells):
        expected = target[:, left:right] < 128
        written = ink[:, left:right]
        area = np.count_nonzero(expected)
        used = np.count_nonzero(written)
        precision = np.count_nonzero(written & _near(expected)) / used if used else 0.
        center = _center(expected)
        drawn = _center(written)
        size = int(center.sum())
        recall = np.count_nonzero(center & _near(written)) / size
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.
        # Tolerance covers positioning error. Quality separately rewards one
        # centered pass, even when both edges are within the 2 mm tolerance.
        alignment = np.count_nonzero(center & written) / size
        economy = min(1., 1.15 * size / max(1, int(drawn.sum())))
        match = f1 * (.5 + .25 * alignment + .25 * economy)
        ratio = used / area
        glyphs.append(dict(
            char=char, precision=precision, recall=recall, f1=f1, area_ratio=ratio,
            center_pixels=size, alignment=alignment, economy=economy, match=match,
            success=min(precision, recall) >= .75 and ratio <= 2.5,
        ))
    return glyphs


WEIGHTS = dict(image=50, grip=20, pressure=15, motion=15)


def score(world, target=None, cells=None):
    """Use the same four components for all targets."""
    if target is None:
        target = load_target()
    ink = ink_mask(world.ink_points)
    glyphs = compare(target, ink, cells)
    # Extra ink from filling an outline must not buy extra travel allowance.
    budget = min(int(ink.sum()), sum(g["center_pixels"] for g in glyphs))
    components = world.quality.components(world.ink_points, budget)
    components["image"] = 100 * sum(g["match"] for g in glyphs) / len(glyphs)
    total = sum(components[k] * w for k, w in WEIGHTS.items()) / 100
    duration = world.tick * world.dt
    pen_up = bool(
        world.ink_points
        and duration - world.ink_points[-1][3] >= .1 - 1e-9
        and world.quality.up_seconds >= .1 - 1e-9
        and world.held and world.tip_height >= .002
    )
    reason = (
        world.failed
        or ("no_pickup" if not world.lifted else "")
        or ("no_ink" if not world.ink_points else "")
        or ("poor_match" if not all(g["success"] for g in glyphs) else "")
        or ("unfinished" if not pen_up else "")
        or "success"
    )
    valid = world.lifted and pen_up and not world.failed
    return dict(success=reason == "success", score=total if valid else 0., reason=reason,
                components=components, strokes=world.quality.fragments,
                lifted=bool(world.lifted), pen_up=pen_up, duration_s=duration, glyphs=glyphs)
