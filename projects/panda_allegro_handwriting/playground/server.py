"""One private HL Lab view, with separate simulation and video requests."""

import base64
import hashlib
import io
import json
import math
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
WORK = Path.cwd() / "workspace"


FONT = HERE / "LXGWWenKaiLite-Regular.ttf"


def sheet(text):
    """Keep the original assessment target byte-for-byte when no text was entered."""
    if not isinstance(text, str):
        raise ValueError("Text must be a string.")
    text = text.strip(" ")
    if not text:
        with Image.open(WORK / "target.png") as original:
            return np.array(original.convert("L")), None
    if sum(1 if c.isascii() else 2 for c in text) > 16:
        raise ValueError("Use up to 8 Han characters or 16 Latin letters, digits or spaces.")
    if not FONT.is_file():
        raise ValueError("Run ./hl setup panda_allegro_handwriting to install the offline Kai font.")
    # Typeset with a shared baseline at high resolution. Fit the entire line,
    # including descenders, before downsampling to the 1 mm target raster.
    font = ImageFont.truetype(str(FONT), 256)
    missing = bytes(font.getmask(chr(0x10ffff)))
    glyphs = []
    cursor = 0
    for char in text:
        if char == " ":
            cursor += 80
            continue
        if not ((char.isascii() and char.isalnum()) or "\u3400" <= char <= "\u9fff"
                or "\U00020000" <= char <= "\U000323af"):
            raise ValueError("Use Chinese characters, English letters, digits and spaces.")
        mask = font.getmask(char)
        if not mask.getbbox() or bytes(mask) == missing:
            raise ValueError(f"The installed font has no glyph for {char}.")
        left, top, right, bottom = font.getbbox(char, anchor="ls")
        glyphs.append((char, cursor - left, cursor, cursor + right - left, top, bottom))
        cursor += right - left + 24
    top = min(g[4] for g in glyphs)
    bottom = max(g[5] for g in glyphs)
    width = glyphs[-1][3]
    height = bottom - top
    scale = min(0.30, 60 / height, 340 / width)
    line = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(line)
    for char, x, *_ in glyphs:
        draw.text((x, -top), char, anchor="ls", fill=0, font=font)
    line = line.resize((round(width*scale), round(height*scale)), Image.Resampling.LANCZOS)
    paper = Image.new("L", (400, 300), 255)
    origin = (400 - line.width) // 2
    paper.paste(line, (origin, 178 - line.height // 2))
    boundaries = [0] + [
        origin + round((a[3] + b[2]) * .5 * line.width / width)
        for a, b in zip(glyphs, glyphs[1:])
    ] + [400]
    cells = [(g[0], boundaries[i], boundaries[i+1]) for i, g in enumerate(glyphs)]
    pixels = np.array(paper)
    if any(not (pixels[:, a:b] < 128).any() for _, a, b in cells):
        raise ValueError("This line is too small to score. Please shorten it.")
    return pixels, cells


def target_preview(params):
    sys.path[:0] = [str(HERE.parent), str(WORK)]
    from evaluation.strokes import supports

    text = params.get("text", "")
    target, cells = sheet(text)
    stream = io.BytesIO()
    Image.fromarray(target).save(stream, "PNG")
    return dict(image=base64.b64encode(stream.getvalue()).decode("ascii"),
                text=text.strip(" ") or "新年好", custom=cells is not None, order=supports(cells))


def source():
    policy = Path("submission/policy.py")
    if not policy.is_file() or not 0 < policy.stat().st_size <= 64 * 1024**2:
        raise ValueError("Select a round with a nonempty policy.py of up to 64 MiB.")
    return policy.read_bytes()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def validate(params):
    seed, pose = params["seed"], params["pose"]
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Enter a whole number between 0 and 4294967295.")
    if (type(pose) is not list or len(pose) != 3 or
            any(type(x) not in (int, float) or not math.isfinite(x) for x in pose)):
        raise ValueError("Expected three finite numbers for the starting pose.")
    x, y, angle = pose
    return seed, (x / 1000, y / 1000, math.radians(angle))


def simulate(params):
    seed, pose = validate(params)
    code = source()
    if digest(code) != params["sha"]:
        raise ValueError("The submission changed. Reopen this playground.")
    sys.path[:0] = [str(HERE.parent), str(WORK)]
    from evaluation.strokes import stroke_score
    from preview import Trace
    from runner import run

    target, cells = sheet(params.get("text", ""))
    trace = Trace()
    metrics = run(code, seed, pose=pose, record=trace.record, timeout=45,
                  target=target, cells=cells, order=stroke_score)
    raw = target.tobytes() + trace.encode()
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        result = Path(tmp) / "trial.bin"
        result.write_bytes(raw)
        result.replace("trial.bin")
    return dict(metrics=metrics, id=digest(raw))


def replay(params):
    sys.path.insert(0, str(HERE.parent))
    from visualization.render import video, MAX_BYTES

    with open("trial.bin", "rb") as f:
        raw = f.read(400 * 300 + MAX_BYTES + 1)
    if len(raw) <= 120000 or digest(raw) != params["id"]:
        raise ValueError("Run a new trial to refresh the replay.")
    with tempfile.TemporaryDirectory(dir=".") as tmp:
        path = Path(tmp) / "trial.mp4"
        target = np.frombuffer(raw, dtype=np.uint8, count=120000).reshape(300, 400)
        video(raw[120000:], path, params["view"], WORK, target=target)
        if path.stat().st_size > 60 * 1024**2:
            raise ValueError("Video exceeds the playground size limit.")
        return path.read_bytes()


def payload(environ):
    data = json.loads(environ["wsgi.input"].read(2049))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object.")
    return data


def application(environ, start_response):
    endpoint = (environ["REQUEST_METHOD"], environ["PATH_INFO"])
    status, mime = "200 OK", "application/json"
    try:
        if endpoint == ("GET", "/policy"):
            code = source()
            data = dict(size=len(code), sha=digest(code))
        elif endpoint == ("POST", "/target"):
            data = target_preview(payload(environ))
        elif endpoint == ("POST", "/simulate"):
            data = simulate(payload(environ))
        elif endpoint == ("POST", "/video"):
            data = replay(payload(environ))
            mime = "video/mp4"
        else:
            status, data = "404 Not Found", dict(error="Unknown endpoint")
    except (ValueError, KeyError, TypeError, RuntimeError, OSError, ImportError, OverflowError) as exc:
        status, data = "400 Bad Request", dict(error=str(exc))
    start_response(status, [("Content-Type", mime)])
    return [data if mime == "video/mp4" else json.dumps(data, allow_nan=False).encode()]
