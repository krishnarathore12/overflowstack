# /// script
# requires-python = ">=3.13"
# dependencies = ["fonttools==4.69.1", "brotli==1.2.1", "uharfbuzz==0.57.0"]
# ///
"""Draws the bent words and button of the hero, for a wide and a tall screen, into src/data/hero-art.json.

Run after changing the words or the well: uv run site/scripts/hero_art.py
"""

import io
import itertools
import json
import math
import urllib.request
from pathlib import Path

import uharfbuzz as hb
from fontTools.ttLib import TTFont

HEADLINE = "Slop sinks here."
FONTS = "https://cdn.jsdelivr.net/npm/@fontsource-variable"
SERIF = f"{FONTS}/newsreader@5/files/newsreader-latin-opsz-normal.woff2"
SANS = f"{FONTS}/instrument-sans@5/files/instrument-sans-latin-wght-normal.woff2"

SCREENS = {
    "wide": {
        "size": [1440, 900],
        "well": {"x": 720, "y": 608, "depth": 338, "width": 218, "far": 236, "near": 98, "pinch": 0.21},
        "headline": {"y": 280, "size": 138, "stretch": 0.94},
        "sentence": {
            "y": 362, "step": 42, "size": 22.5, "width": 19,
            "lines": ["Paste one prompt, and your agent cleans up", "its own mess before you see it."],
        },
        "button": {"top": 456, "bottom": 520, "width": 206, "size": 20, "letters": 17.4, "icon": 18.5},
        "bright": 520,
        "spacing": 23,
        "weight": 1,
    },
    "tall": {
        "size": [390, 844],
        "well": {"x": 195, "y": 596, "depth": 236, "width": 104, "far": 190, "near": 82, "pinch": 0.16},
        "headline": {"y": 236, "size": 67, "stretch": 0.9},
        "sentence": {
            "y": 290, "step": 30, "size": 19, "width": 16.6,
            "lines": ["Paste one prompt, and your", "agent cleans up its own mess", "before you see it."],
        },
        "button": {"top": 390, "bottom": 444, "width": 186, "size": 18.5, "letters": 16.4, "icon": 17.5},
        "bright": 455,
        "spacing": 17,
        "weight": 0.62,
    },
}


def load(url, **axes):
    with urllib.request.urlopen(url) as response:
        source = TTFont(io.BytesIO(response.read()))
    source.flavor = None
    plain = io.BytesIO()
    source.save(plain)
    face = hb.Face(plain.getvalue())
    font = hb.Font(face)
    font.set_variations(axes)
    return font, face.upem


class Sheet:
    def __init__(self, well):
        self.well = well

    def dip(self, x, y):
        w = self.well
        reach = w["far"] if y < w["y"] else w["near"]
        return w["depth"] / (1 + ((x - w["x"]) / w["width"]) ** 2 + ((y - w["y"]) / reach) ** 2) ** 1.25

    def narrow(self, y):
        return 1 - self.well["pinch"] * self.dip(self.well["x"], y) / self.well["depth"]

    def bend(self, point):
        x, y = point
        middle = self.well["x"]
        return middle + (x - middle) * self.narrow(y), y + self.dip(x, y)

    def flat(self, shown):
        low, high = -900.0, 900.0
        for _ in range(60):
            y = (low + high) / 2
            low, high = (y, high) if y + self.dip(self.well["x"], y) < shown else (low, y)
        return low

    def stretch(self, y):
        x = self.well["x"]
        return 1 + (self.dip(x, y + 1) - self.dip(x, y - 1)) / 2


def between(a, b, t):
    return a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t


def spread(face, text, size, tracking=0.0):
    font, upem = face
    buffer = hb.Buffer()
    buffer.add_str(text)
    buffer.guess_segment_properties()
    hb.shape(font, buffer)
    scale, advance, glyphs = size / upem, 0.0, []
    for info, position in zip(buffer.glyph_infos, buffer.glyph_positions, strict=True):
        glyphs.append((info.codepoint, advance))
        advance += position.x_advance * scale + tracking * size
    return glyphs, advance - tracking * size


def write(sheet, face, text, size, tracking, baseline, widen, left=None):
    font, upem = face
    scale = size / upem
    glyphs, length = spread(face, text, size, tracking)
    if left is None:
        left = sheet.well["x"] - length * widen / 2
    path, pen = [], {"at": (0.0, 0.0), "offset": 0.0}

    def show(point):
        x, y = sheet.bend(point)
        return f"{x:.1f} {y:.1f}"

    def place(x, y):
        return left + (pen["offset"] + x * scale) * widen, baseline - y * scale

    def move(x, y, _):
        pen["at"] = place(x, y)
        path.append(f"M{show(pen['at'])}")

    def line(x, y, _):
        end = place(x, y)
        steps = max(1, round(math.dist(pen["at"], end) / 12))
        path.extend(f"L{show(between(pen['at'], end, i / steps))}" for i in range(1, steps + 1))
        pen["at"] = end

    def curve(cx, cy, x, y, _):
        start, control, end = pen["at"], place(cx, cy), place(x, y)
        parts = max(1, math.ceil(math.dist(start, end) / 24))
        for i in range(parts):
            a, b = i / parts, (i + 1) / parts
            middle = between(between(start, control, a), between(control, end, a), b)
            last = between(between(start, control, b), between(control, end, b), b)
            path.append(f"Q{show(middle)} {show(last)}")
        pen["at"] = end

    draw = hb.DrawFuncs()
    draw.set_move_to_func(move)
    draw.set_line_to_func(line)
    draw.set_quadratic_to_func(curve)
    draw.set_close_path_func(lambda _: path.append("Z"))
    for glyph, offset in glyphs:
        pen["offset"] = offset
        font.draw_glyph(glyph, draw)
    return "".join(path)


def rounded(x, y, width, height, radius):
    corners = ((x + width - radius, y + radius, -90), (x + width - radius, y + height - radius, 0),
               (x + radius, y + height - radius, 90), (x + radius, y + radius, 180))
    return [
        (cx + radius * math.cos(math.radians(start + turn)), cy + radius * math.sin(math.radians(start + turn)))
        for cx, cy, start in corners
        for turn in range(0, 91, 10)
    ]


def trace(sheet, points, step, close=True):
    if close:
        points = [*points, points[0]]
    shown = [points[0]]
    for a, b in itertools.pairwise(points):
        steps = max(1, math.ceil(math.dist(a, b) / step))
        shown += [between(a, b, i / steps) for i in range(1, steps + 1)]
    return "M" + "L".join(f"{x:.1f} {y:.1f}" for x, y in map(sheet.bend, shown)) + ("Z" if close else "")


COPY_BACK = [(2.6, 10.5), (1.4, 9.6), (1, 8.6), (1, 2.6), (1.4, 1.5), (2.6, 1), (8.6, 1), (9.7, 1.5), (10.3, 2.6)]
ICONS = {
    "copy": [(rounded(5.5, 5.5, 9.5, 9.5, 1.8), True), (COPY_BACK, False)],
    "check": [([(2.5, 8.6), (6.3, 12.4), (13.5, 4.4)], False)],
}


def press(sheet, button, face):
    """The bent button: its shape, and the icon and words for before and after a copy."""
    top, bottom = sheet.flat(button["top"]), sheet.flat(button["bottom"])
    middle = (top + bottom) / 2
    pull, narrow = sheet.stretch(middle), sheet.narrow(middle)
    width = button["width"] / narrow
    size = button["size"] / pull**0.95
    widen = button["letters"] / size / narrow
    across, down = button["icon"] / 16 / narrow, button["icon"] / 16 / pull
    gap = button["icon"] * 1.62 / narrow

    def face_of(icon, text):
        left = sheet.well["x"] - (gap + spread(face, text, size)[1] * widen) / 2
        marks = "".join(
            trace(sheet, [(left + x * across, middle + (y - 8) * down) for x, y in points], 2, close)
            for points, close in ICONS[icon]
        )
        return {"icon": marks, "label": write(sheet, face, text, size, 0, middle + size * 0.35, widen, left + gap)}

    shape = rounded(sheet.well["x"] - width / 2, top, width, bottom - top, 4)
    xs, ys = zip(*(sheet.bend(point) for point in shape), strict=True)
    low = sheet.bend((sheet.well["x"], bottom))[1]
    x, y = math.floor(min(xs)), math.floor(min(ys))
    return {
        "box": [x, y, math.ceil(max(xs)) - x, math.ceil(low) - y],
        "shape": trace(sheet, shape, 4),
        "ready": face_of("copy", "Copy prompt"),
        "copied": face_of("check", "Copied"),
    }


def lines(sheet, screen, first, step):
    end, spacing = screen["size"][1] * 1.6, screen["spacing"]
    bright = sheet.flat(screen["bright"])
    y, rows = first - step * math.ceil((first + 420) / step), []
    while y < end:
        rows.append(round(y, 1))
        y += step + (spacing - step) * min(1, max(0, (y - bright + 40) / 150))
    return rows, round(bright, 1)


def draw(screen, serif, sans, strong):
    sheet = Sheet(screen["well"])
    title, sentence = screen["headline"], screen["sentence"]
    y = sheet.flat(title["y"])
    middle = y - title["size"] / 4
    pull = sheet.stretch(middle)
    headline = write(
        sheet, serif, HEADLINE, title["size"] / pull**0.6, -0.03, y, pull**0.25 / sheet.narrow(middle) * title["stretch"]
    )
    y = sheet.flat(sentence["y"])
    pull = sheet.stretch(y + 8)
    step, size = sentence["step"] / pull, sentence["size"] / pull**0.95
    words = "".join(
        write(sheet, sans, text, size, 0, y + i * step, sentence["width"] / size / sheet.narrow(y))
        for i, text in enumerate(sentence["lines"])
    )
    rows, bright = lines(sheet, screen, y + 0.29 * step, step)
    kept = {key: screen[key] for key in ("size", "well", "weight")}
    button = press(sheet, screen["button"], strong)
    return kept | {"rows": rows, "bright": bright, "headline": headline, "sentence": words, "button": button}


serif = load(SERIF, wght=300, opsz=72)
sans = load(SANS, wght=430)
strong = load(SANS, wght=600)
target = Path(__file__).parents[1] / "src/data/hero-art.json"
target.write_text(json.dumps({name: draw(screen, serif, sans, strong) for name, screen in SCREENS.items()}) + "\n")
print(f"{target.name}: {target.stat().st_size // 1024} KB")
