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


def compare(target, ink, cells=None):
    """Per-cell match. Every ink pixel counts, including stray marks in margins."""
    glyphs = []
    for char, left, right in validate_target(target, cells):
        expected = target[:, left:right] < 128
        written = ink[:, left:right]
        area = np.count_nonzero(expected)
        used = np.count_nonzero(written)
        precision = np.count_nonzero(written & _near(expected)) / used if used else 0.
        recall = np.count_nonzero(expected & _near(written)) / area
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.
        ratio = used / area
        glyphs.append(dict(
            char=char, precision=precision, recall=recall, f1=f1, area_ratio=ratio,
            success=min(precision, recall) >= .75 and .35 <= ratio <= 2.5,
        ))
    return glyphs


WEIGHTS = dict(image=40, grip=20, order=15, pressure=15, motion=10)


def score(world, target=None, cells=None, *, order=None):
    """The trusted judge can supply an optional stroke comparison callback."""
    if target is None:
        target = load_target()
    ink = ink_mask(world.ink_points)
    glyphs = compare(target, ink, cells)
    components = world.quality.components(world.ink_points, int(ink.sum()))
    components["image"] = 100 * sum(g["f1"] for g in glyphs) / len(glyphs)
    components["order"] = order(world.ink_points, target, cells) if order else None
    active = {k: w for k, w in WEIGHTS.items() if components[k] is not None}
    total = sum(components[k] * w for k, w in active.items()) / sum(active.values())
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
