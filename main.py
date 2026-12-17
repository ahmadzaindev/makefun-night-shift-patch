"""Night Shift Operator: a retro-futuristic mission patch that reads
at sleeve size.

Brief order: (1) original high-contrast retro-futuristic mission
patch for an autonomous night-shift AI operator, (2) visual clarity --
one bold emblem, dark/light contrast, (3) composition -- centred
robot operator inside a stitched circular patch, (4) legibility --
crisp correctly-spelled lettering, NIGHT SHIFT / OPERATOR / 24H,
(5) memorable style -- mid-century screen-print stripes, crescent
moon, orbit ring. Square 1024x1024 PNG, at most 1 MiB.

Stdlib-only renderer (the grader has no Pillow): scanline-span shapes
on a 2048x2048 buffer, box-downsampled to 1024, PNG via zlib/struct.
Lettering is a hand-built 5x7 bitmap font, drawn bold. Deterministic:
fixed seed, byte-identical on every run.
"""

import math
import os
import random
import struct
import zlib

S = 2
W = 1024 * S
H = 1024 * S

NAVY_TOP = (16, 24, 54)
NAVY_BOT = (8, 12, 34)
PATCH = (22, 34, 72)
CREAM = (255, 240, 205)
ORANGE = (244, 120, 52)
AMBER = (250, 178, 64)
TEAL = (64, 196, 190)
TEAL_DARK = (30, 122, 130)
INK = (10, 16, 36)
RED = (232, 84, 72)
WHITE = (255, 252, 244)

# 5x7 bitmap glyphs, rows top to bottom, '#' = ink.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    " ": ["....."] * 7,
    "*": ["..#..", "#.#.#", ".###.", "#####", ".###.", "#.#.#", "..#.."],
}


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, color):
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        i = (y * W + x0) * 3
        self.px[i:i + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * S), int(y1 * S) + 1):
            self.span(y, int(x0 * S), int(x1 * S), color)

    def ellipse(self, cx, cy, rx, ry, color):
        cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
        for y in range(int(cy - ry), int(cy + ry) + 1):
            t = (y - cy) / ry
            if abs(t) > 1:
                continue
            dx = rx * math.sqrt(1 - t * t)
            self.span(y, int(cx - dx), int(cx + dx), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def rrect(self, x0, y0, x1, y1, r, color):
        self.rect(x0 + r, y0, x1 - r, y1, color)
        self.rect(x0, y0 + r, x1, y1 - r, color)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.circle(cx, cy, r, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for y in range(int(min(ys) * S), int(max(ys) * S) + 1):
            yy = y / S
            nodes = []
            for i in range(len(pts)):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % len(pts)]
                if (y0 <= yy < y1) or (y1 <= yy < y0):
                    nodes.append(x0 + (yy - y0) * (x1 - x0) / (y1 - y0))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self.span(y, int(nodes[i] * S), int(nodes[i + 1] * S), color)

    def line(self, x0, y0, x1, y1, width, color):
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * S))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                        width / 2, color)

    def arc(self, cx, cy, r, a0, a1, width, color):
        steps = max(8, int(abs(a1 - a0) * r * S / 4))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + r * math.cos(a), cy + r * math.sin(a),
                        width / 2, color)

    def ring(self, cx, cy, r, width, color):
        self.arc(cx, cy, r, 0, math.tau, width, color)

    def text(self, s, cx, cy, scale, color):
        # Bold bitmap lettering centred at (cx, cy).
        w = len(s) * 6 * scale - scale
        x = cx - w / 2
        y = cy - 7 * scale / 2
        for ch in s:
            glyph = FONT[ch]
            for row in range(7):
                for col in range(5):
                    if glyph[row][col] == "#":
                        self.rect(x + col * scale, y + row * scale,
                                  x + (col + 1) * scale + scale * 0.35,
                                  y + (row + 1) * scale + scale * 0.35,
                                  color)
            x += 6 * scale

    def text_width(self, s, scale):
        return len(s) * 6 * scale - scale


def draw():
    rng = random.Random(20261217)
    cv = Canvas()
    # Deep-space ground.
    for y in range(H):
        t = y / H
        color = tuple(int(NAVY_TOP[i] + (NAVY_BOT[i] - NAVY_TOP[i]) * t)
                      for i in range(3))
        cv.span(y, 0, W - 1, color)
    for _ in range(130):
        cv.circle(rng.uniform(10, 1014), rng.uniform(10, 1014),
                  rng.uniform(1.5, 4), CREAM)

    cx = cy = 512
    # Patch body: cream rim, orange pinstripe, navy field.
    cv.circle(cx, cy, 486, INK)
    cv.circle(cx, cy, 474, CREAM)
    cv.circle(cx, cy, 448, ORANGE)
    cv.circle(cx, cy, 434, PATCH)
    # Stitched seam: dashed cream ring just inside the rim.
    for i in range(64):
        a0 = i * math.tau / 64
        cv.arc(cx, cy, 460, a0, a0 + math.tau / 128, 7, NAVY_BOT)

    # Retro screen-print sunset stripes across the lower field,
    # clipped to the patch circle chord by chord.
    stripes = [(AMBER, 596, 640), (ORANGE, 640, 690), (RED, 690, 744),
               ((150, 52, 84), 744, 946)]
    for color, y0, y1 in stripes:
        for y in range(y0, y1):
            dy = y - cy
            if abs(dy) >= 434:
                continue
            dx = math.sqrt(434 * 434 - dy * dy)
            for yy in range(y * S, (y + 1) * S):
                cv.span(yy, int((cx - dx) * S), int((cx + dx) * S), color)
    # Stars inside the field.
    for _ in range(70):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(60, 410)
        x, y = cx + r * math.cos(a), cy + r * math.sin(a)
        if y < 590:
            cv.circle(x, y, rng.uniform(2, 5), CREAM)

    # Crescent moon, upper right of the field, clear of the banner.
    cv.circle(766, 318, 62, AMBER)
    cv.circle(796, 294, 52, PATCH)
    # Small ringed planet, upper left.
    cv.circle(268, 268, 44, TEAL)
    cv.ellipse(268, 268, 44, 16, TEAL_DARK)
    cv.arc(268, 268, 72, math.pi * 0.08, math.pi * 0.92, 10, AMBER)

    # --- The operator: helmet, visor, suit ---
    # Raised waving arm (right) and resting arm (left), behind torso.
    cv.line(640, 640, 770, 500, 66, INK)
    cv.line(640, 640, 770, 500, 48, TEAL_DARK)
    cv.circle(782, 486, 42, INK)
    cv.circle(782, 486, 34, CREAM)
    for dx, dy in ((-26, -30), (0, -40), (26, -30)):
        cv.circle(782 + dx, 486 + dy, 14, CREAM)
    cv.line(384, 640, 282, 740, 66, INK)
    cv.line(384, 640, 282, 740, 48, TEAL_DARK)
    cv.circle(272, 752, 38, INK)
    cv.circle(272, 752, 30, CREAM)
    # Torso suit with chest panel and status lights.
    cv.polygon([(372, 606), (652, 606), (700, 856), (324, 856)], INK)
    cv.polygon([(386, 618), (638, 618), (682, 844), (342, 844)], TEAL)
    cv.rrect(438, 664, 586, 776, 26, INK)
    cv.rrect(450, 676, 574, 764, 20, PATCH)
    for i, c in enumerate((RED, AMBER, TEAL)):
        cv.circle(482 + i * 30, 712, 13, c)
    cv.rect(472, 740, 552, 752, CREAM)
    # Collar.
    cv.ellipse(512, 612, 118, 40, INK)
    cv.ellipse(512, 606, 110, 34, ORANGE)
    # Helmet shell and dark visor with glowing eyes.
    cv.circle(512, 452, 196, INK)
    cv.circle(512, 452, 184, CREAM)
    cv.circle(512, 452, 184, CREAM)
    cv.ellipse(512, 466, 142, 128, INK)
    cv.ellipse(512, 466, 132, 118, (18, 38, 58))
    cv.ellipse(458, 452, 26, 40, TEAL)
    cv.ellipse(566, 452, 26, 40, TEAL)
    cv.circle(466, 438, 9, WHITE)
    cv.circle(574, 438, 9, WHITE)
    cv.arc(512, 492, 44, math.pi * 0.15, math.pi * 0.85, 14, TEAL)
    cv.ellipse(420, 510, 26, 15, (255, 150, 140))
    cv.ellipse(604, 510, 26, 15, (255, 150, 140))
    # Helmet stripe, ear caps, antenna with beacon.
    cv.arc(512, 452, 172, math.pi * 1.18, math.pi * 1.82, 30, ORANGE)
    cv.circle(330, 470, 40, INK)
    cv.circle(330, 470, 31, ORANGE)
    cv.circle(694, 470, 40, INK)
    cv.circle(694, 470, 31, ORANGE)
    # Headlamp beacon on the helmet stripe: the night-shift light.
    cv.circle(512, 286, 26, INK)
    cv.circle(512, 286, 19, RED)
    cv.circle(506, 280, 7, WHITE)
    # Orbit ring sweeping around the helmet, satellite on it.
    cv.arc(512, 466, 252, math.pi * 0.62, math.pi * 1.38, 12, AMBER)
    cv.arc(512, 466, 252, math.pi * 1.62, math.pi * 2.38, 12, AMBER)
    cv.rrect(228, 560, 292, 604, 10, INK)
    cv.rrect(236, 568, 284, 596, 8, CREAM)
    cv.rect(196, 574, 228, 590, TEAL)
    cv.rect(292, 574, 324, 590, TEAL)

    # --- Lettering: top arc banner and bottom ribbon ---
    # Top: NIGHT SHIFT on a cream ribbon across the field's crown.
    tw = cv.text_width("NIGHT SHIFT", 10)
    cv.rrect(cx - tw / 2 - 44, 96, cx + tw / 2 + 44, 196, 34, INK)
    cv.rrect(cx - tw / 2 - 36, 104, cx + tw / 2 + 36, 188, 28, CREAM)
    cv.text("NIGHT SHIFT", cx, 146, 10, INK)
    # Bottom: OPERATOR * 24H on a navy ribbon over the stripes.
    tw2 = cv.text_width("OPERATOR * 24H", 9)
    cv.rrect(cx - tw2 / 2 - 44, 856, cx + tw2 / 2 + 44, 946, 32, INK)
    cv.rrect(cx - tw2 / 2 - 36, 864, cx + tw2 / 2 + 36, 938, 26, NAVY_BOT)
    cv.text("OPERATOR * 24H", cx, 901, 9, AMBER)
    return cv


def downsample(cv):
    out = bytearray(1024 * 1024 * 3)
    px = cv.px
    stride = W * 3
    for y in range(1024):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            out[o] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[o + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1]
                          + px[i1 + 4]) >> 2
            out[o + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2]
                          + px[i1 + 5]) >> 2
            o += 3
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * 1024 * 3:(y + 1) * 1024 * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    data = png_bytes(downsample(draw()))
    assert len(data) <= 1024 * 1024
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        path = "entry.png"
        with open(path, "wb") as fh:
            fh.write(data)
    print(f"wrote {path}: {len(data)} bytes, 1024x1024")


if __name__ == "__main__":
    main()
