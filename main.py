#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Draws a single 1024x1024 PNG of the inside of a fridge at 3 a.m.:
a cookie is sneaking off with a midnight snack when the milk carton
catches it red-handed in the beam of a flashlight.

Standard library only (zlib + struct + math + os + sys + hashlib):
a tiny software rasterizer draws every shape straight into an RGB
buffer and a small PNG encoder writes the file. No Pillow, no system
fonts, no external files, no network, no randomness -- every run
writes the same bytes.

Writes to $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
"""

import hashlib
import math
import os
import struct
import sys
import zlib

W = H = 1024
OUT_NAME = "entry.png"

# --- palette: cold fridge blues, warm cookie + flashlight beam --------
NAVY_TOP = (13, 43, 61)
NAVY_BOT = (6, 20, 32)
WALL_LINE = (38, 84, 108)
SHELF_GLASS = (150, 205, 225)
SHELF_EDGE = (210, 240, 248)
BULB = (255, 244, 200)
COOKIE = (214, 164, 96)
COOKIE_DARK = (176, 124, 62)
CHIP = (74, 48, 28)
MILK_WHITE = (240, 246, 248)
MILK_BLUE = (52, 120, 180)
MILK_CAP = (38, 90, 150)
INK = (24, 32, 40)
WHITE = (255, 255, 255)
RED = (214, 58, 48)
RED_DARK = (120, 20, 15)
DARK = (2, 8, 14)


class Canvas:
    """An RGB buffer with a few filled-shape primitives."""

    def __init__(self):
        self.px = bytearray(W * H * 3)

    # -- spans ---------------------------------------------------------
    def span(self, y, x0, x1, rgb):
        if y < 0 or y >= H:
            return
        if x0 < 0:
            x0 = 0
        if x1 > W:
            x1 = W
        if x0 >= x1:
            return
        o = (y * W + x0) * 3
        self.px[o:o + 3 * (x1 - x0)] = bytes(rgb) * (x1 - x0)

    def span_blend(self, y, x0, x1, rgb, a):
        if a <= 0:
            return
        if a >= 255:
            self.span(y, x0, x1, rgb)
            return
        if y < 0 or y >= H:
            return
        if x0 < 0:
            x0 = 0
        if x1 > W:
            x1 = W
        if x0 >= x1:
            return
        px = self.px
        ia = 255 - a
        r, g, b = rgb
        o = (y * W + x0) * 3
        for _ in range(x1 - x0):
            px[o] = (px[o] * ia + r * a) // 255
            px[o + 1] = (px[o + 1] * ia + g * a) // 255
            px[o + 2] = (px[o + 2] * ia + b * a) // 255
            o += 3

    # -- rectangles ----------------------------------------------------
    def rect(self, x0, y0, x1, y1, rgb, alpha=255):
        span = self.span_blend if alpha < 255 else self.span
        for y in range(max(y0, 0), min(y1, H)):
            span(y, x0, x1, rgb, alpha) if alpha < 255 else span(y, x0, x1, rgb)

    # -- ellipses ------------------------------------------------------
    def ellipse(self, x0, y0, x1, y1, rgb, alpha=255, outline=None, ow=0):
        if outline is not None:
            self.ellipse(x0 - ow, y0 - ow, x1 + ow, y1 + ow, outline, alpha)
            self.ellipse(x0, y0, x1, y1, rgb, alpha)
            return
        cx = (x0 + x1) / 2.0
        cy = (y0 + y1) / 2.0
        rx = (x1 - x0) / 2.0
        ry = (y1 - y0) / 2.0
        if rx <= 0 or ry <= 0:
            return
        span = self.span_blend if alpha < 255 else self.span
        for y in range(max(y0, 0), min(y1 + 1, H)):
            dy = (y - cy) / ry
            if dy < -1.0 or dy > 1.0:
                continue
            dx = rx * math.sqrt(1.0 - dy * dy)
            xa = int(math.ceil(cx - dx))
            xb = int(math.floor(cx + dx)) + 1
            if alpha < 255:
                span(y, xa, xb, rgb, alpha)
            else:
                span(y, xa, xb, rgb)

    def circle(self, cx, cy, r, rgb, alpha=255, outline=None, ow=0):
        self.ellipse(cx - r, cy - r, cx + r, cy + r, rgb, alpha, outline, ow)

    # -- lines (thick, with round caps) --------------------------------
    def line(self, x0, y0, x1, y1, rgb, w=1, alpha=255):
        dx, dy = x1 - x0, y1 - y0
        length = math.hypot(dx, dy)
        if length == 0:
            self.circle(x0, y0, max(w // 2, 1), rgb, alpha)
            return
        nx, ny = -dy / length * w / 2.0, dx / length * w / 2.0
        poly = [(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)]
        self.polygon(poly, rgb, alpha)
        r = max(w // 2, 1)
        self.circle(x0, y0, r, rgb, alpha)
        self.circle(x1, y1, r, rgb, alpha)

    # -- polygons (scanline fill) --------------------------------------
    def polygon(self, pts, rgb, alpha=255, outline=None, ow=0):
        if outline is not None:
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                self.line(int(round(x0)), int(round(y0)),
                          int(round(x1)), int(round(y1)), outline, ow, alpha)
        ys = [p[1] for p in pts]
        ymin, ymax = int(min(ys)), int(max(ys))
        n = len(pts)
        span = self.span_blend if alpha < 255 else self.span
        for y in range(max(ymin, 0), min(ymax + 1, H)):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= yc < y1) or (y1 <= yc < y0):
                    xs.append(x0 + (yc - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                xa = int(math.ceil(xs[i]))
                xb = int(math.floor(xs[i + 1])) + 1
                if alpha < 255:
                    span(y, xa, xb, rgb, alpha)
                else:
                    span(y, xa, xb, rgb)

    # -- rounded rectangles --------------------------------------------
    def rrect(self, x0, y0, x1, y1, r, rgb, outline=None, ow=0):
        if outline is not None:
            self.rrect(x0 - ow, y0 - ow, x1 + ow, y1 + ow, r + ow, outline)
            self.rrect(x0, y0, x1, y1, r, rgb)
            return
        self.rect(x0, y0 + r, x1, y1 - r, rgb)
        self.rect(x0 + r, y0, x1 - r, y0 + r, rgb)
        self.rect(x0 + r, y1 - r, x1 - r, y1, rgb)
        self.circle(x0 + r, y0 + r, r, rgb)
        self.circle(x1 - r, y0 + r, r, rgb)
        self.circle(x0 + r, y1 - r, r, rgb)
        self.circle(x1 - r, y1 - r, r, rgb)

    # -- arcs (sampled, for the little smiles) -------------------------
    def arc(self, x0, y0, x1, y1, a0, a1, rgb, w=3):
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        rx, ry = (x1 - x0) / 2.0, (y1 - y0) / 2.0
        steps = max(int(abs(a1 - a0) / 2), 8)
        for i in range(steps + 1):
            a = math.radians(a0 + (a1 - a0) * i / steps)
            self.circle(int(round(cx + rx * math.cos(a))),
                        int(round(cy + ry * math.sin(a))),
                        max(w // 2, 1), rgb)


# --- 5x7 pixel font (only the glyphs this picture needs) --------------
FONT = {
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
}


def draw_text(cv, x, y, s, scale, rgb, shadow=None):
    if shadow is not None:
        draw_text(cv, x + max(2, scale // 5), y + max(2, scale // 5),
                  s, scale, shadow)
    cx = x
    for ch in s:
        glyph = FONT.get(ch)
        if glyph is None:
            cx += 6 * scale
            continue
        for row, line in enumerate(glyph):
            for col, cell in enumerate(line):
                if cell == "#":
                    cv.rect(cx + col * scale, y + row * scale,
                            cx + (col + 1) * scale, y + (row + 1) * scale,
                            rgb)
        cx += 6 * scale


def draw_shelf(cv, y):
    """One glass shelf across the fridge."""
    cv.rect(70, y, 954, y + 14, (120, 175, 200))
    cv.rect(70, y, 954, y + 5, SHELF_GLASS)
    cv.rect(70, y + 14, 954, y + 16, SHELF_EDGE)


def draw_clock(cv):
    """Little round clock on the back wall: hands at 3:00."""
    cx, cy, r = 150, 130, 52
    cv.ellipse(cx - r, cy - r, cx + r, cy + r, (235, 242, 246),
               outline=(120, 150, 165), ow=5)
    cv.circle(cx, cy, 5, INK)
    cv.line(cx, cy, cx + 30, cy, INK, 7)      # hour hand -> 3 o'clock
    cv.line(cx, cy, cx, cy - 32, INK, 5)      # minute hand -> 12
    for ang in (0, 90, 180, 270):
        x = cx + int(40 * math.cos(math.radians(ang)))
        y = cy + int(40 * math.sin(math.radians(ang)))
        cv.circle(x, y, 3, INK)


def draw_eggs(cv):
    """Row of eggs in a carton on the top shelf, one peeking."""
    cv.rrect(120, 250, 330, 305, 10, (200, 220, 230),
             outline=(150, 180, 195), ow=3)
    for x in (150, 195, 240, 285):
        cv.ellipse(x, 205, x + 34, 255, (250, 248, 240),
                   outline=(200, 200, 195), ow=2)
    # the middle egg is awake and watching
    cv.ellipse(228, 218, 238, 228, INK)
    cv.ellipse(252, 218, 262, 228, INK)
    cv.arc(232, 232, 258, 248, 10, 170, INK, 3)


def draw_pickle_jar(cv):
    """Pickle jar on the top shelf, lid on, pickles inside."""
    cv.rrect(700, 165, 830, 300, 18, (170, 210, 190),
             outline=(110, 150, 125), ow=4)
    cv.rrect(700, 165, 830, 200, 12, (90, 130, 90))
    for x, y, h in ((720, 215, 70), (755, 210, 80), (790, 218, 68)):
        cv.rrect(x, y, x + 26, y + h, 13, (96, 160, 70),
                 outline=(60, 110, 45), ow=3)
        cv.ellipse(x + 8, y + 12, x + 18, y + 22, (60, 110, 45))


def draw_cheese(cv):
    """Cheese wedge with holes, bottom shelf."""
    cv.polygon([(120, 880), (300, 880), (300, 800), (120, 845)],
               (250, 205, 80), outline=(200, 150, 40), ow=4)
    cv.polygon([(120, 845), (300, 800), (300, 880), (120, 880)],
               (245, 190, 60))
    for x, y, r in ((180, 855, 12), (240, 848, 9), (210, 868, 7)):
        cv.circle(x, y, r, (215, 160, 45))


def draw_jam(cv):
    """Small jam jar on the bottom shelf, between cheese and ketchup."""
    cv.rrect(560, 815, 650, 905, 14, (190, 60, 90),
             outline=(130, 35, 60), ow=4)
    cv.rrect(568, 800, 642, 822, 8, (230, 210, 120))
    cv.rect(566, 840, 644, 872, (250, 248, 240))
    cv.ellipse(592, 846, 604, 858, INK)
    cv.ellipse(612, 846, 624, 858, INK)
    cv.arc(598, 856, 622, 870, 10, 170, INK, 3)


def draw_ketchup(cv):
    """Ketchup bottle, bottom shelf right."""
    cv.rrect(860, 780, 920, 905, 16, (200, 40, 35),
             outline=(140, 25, 25), ow=4)
    cv.polygon([(878, 780), (902, 780), (896, 735), (884, 735)],
               (200, 40, 35), outline=(140, 25, 25), ow=3)
    cv.rect(880, 722, 900, 738, (250, 250, 250))
    cv.rect(866, 815, 914, 860, (250, 248, 240))
    cv.ellipse(884, 822, 896, 834, INK)
    cv.ellipse(898, 822, 910, 834, INK)


def draw_cookie(cv):
    """The thief: a round cookie sneaking left, sack over its shoulder,
    caught mid-step in the flashlight beam."""
    cx, cy, r = 330, 640, 118
    cv.ellipse(cx - 105, cy + 118, cx + 105, cy + 148, (4, 14, 22))
    # legs mid-sneak (one forward, one back, tiptoe)
    cv.line(cx - 35, cy + 95, cx - 55, cy + 150, COOKIE_DARK, 16)
    cv.line(cx + 30, cy + 95, cx + 70, cy + 140, COOKIE_DARK, 16)
    cv.ellipse(cx - 72, cy + 142, cx - 38, cy + 158, COOKIE_DARK)
    cv.ellipse(cx + 55, cy + 132, cx + 89, cy + 148, COOKIE_DARK)
    # sack slung over the shoulder, lumpy with stolen snacks --
    # big enough to read at thumbnail size, sticking out past the body
    cv.polygon([(cx + 55, cy - 75), (cx + 165, cy - 130),
                (cx + 195, cy - 35), (cx + 105, cy + 15)],
               (196, 164, 110), outline=(140, 110, 60), ow=4)
    cv.line(cx + 55, cy - 75, cx + 165, cy - 130, (140, 110, 60), 5)
    # tied neck of the sack
    cv.polygon([(cx + 158, cy - 138), (cx + 178, cy - 158),
                (cx + 192, cy - 128), (cx + 168, cy - 118)],
               (140, 110, 60))
    cv.ellipse(cx + 148, cy - 118, cx + 168, cy - 98, COOKIE)
    cv.ellipse(cx + 172, cy - 104, cx + 192, cy - 84, COOKIE)
    cv.ellipse(cx + 160, cy - 78, cx + 176, cy - 62, (120, 90, 45))
    # arm reaching back to hold the sack
    cv.line(cx + 75, cy + 10, cx + 130, cy - 70, COOKIE_DARK, 14)
    # other arm stretched forward, frozen
    cv.line(cx - 95, cy + 20, cx - 150, cy - 10, COOKIE_DARK, 14)
    cv.ellipse(cx - 162, cy - 22, cx - 138, cy + 2, COOKIE_DARK)
    # body
    cv.ellipse(cx - r, cy - r, cx + r, cy + r, COOKIE,
               outline=COOKIE_DARK, ow=6)
    # chocolate chips
    for x, y, cr in ((-70, -55, 14), (45, -75, 12), (80, 20, 13),
                     (-45, 55, 12), (15, 70, 11), (-85, 10, 10)):
        cv.circle(cx + x, cy + y, cr, CHIP)
    # crumbs falling from the sack
    for x, y, cr in ((505, 650, 7), (525, 685, 5), (485, 700, 6)):
        cv.circle(x, y, cr, COOKIE_DARK)
    # wide scared eyes looking right, at the milk
    for ex in (-42, 38):
        cv.ellipse(cx + ex - 22, cy - 45, cx + ex + 22, cy - 1,
                   WHITE, outline=INK, ow=3)
        cv.ellipse(cx + ex + 2, cy - 32, cx + ex + 18, cy - 16, INK)
    # nervous eyebrows
    cv.line(cx - 66, cy - 62, cx - 20, cy - 52, INK, 5)
    cv.line(cx + 16, cy - 52, cx + 62, cy - 62, INK, 5)
    # small open mouth: a caught "o"
    cv.ellipse(cx - 14, cy + 38, cx + 14, cy + 66, (120, 40, 35),
               outline=INK, ow=3)
    # sweat drop
    cv.polygon([(cx - 95, cy - 95), (cx - 83, cy - 72),
                (cx - 107, cy - 72)], (170, 220, 245))
    cv.ellipse(cx - 107, cy - 80, cx - 83, cy - 60, (170, 220, 245))
    # big red "!" above the cookie: CAUGHT
    draw_text(cv, cx - 28, cy - r - 150, "!", 20, RED, shadow=RED_DARK)


def draw_milk(cv):
    """The guard: a milk carton holding a flashlight, beam on the cookie."""
    x0, y0, x1, y1 = 700, 480, 860, 830
    cv.ellipse(x0 - 15, y1 - 8, x1 + 15, y1 + 22, (4, 14, 22))
    cv.rrect(x0, y0, x1, y1, 10, MILK_WHITE,
             outline=(160, 190, 205), ow=4)
    # gable top
    cv.polygon([(x0, y0), (x1, y0), (x1 - 18, y0 - 55),
                (x0 + 18, y0 - 55)], MILK_WHITE,
               outline=(160, 190, 205), ow=4)
    cv.line(x0 + 18, y0 - 55, x1 - 18, y0 - 55, MILK_CAP, 6)
    # cap
    cv.rrect(x0 + 55, y0 - 78, x1 - 55, y0 - 52, 8, MILK_CAP)
    # blue band + MILK label
    cv.rect(x0, y0 + 150, x1, y0 + 215, MILK_BLUE)
    draw_text(cv, x0 + 40, y0 + 158, "MILK", 5, WHITE)
    # cow spots
    cv.ellipse(x0 + 18, y0 + 60, x0 + 55, y0 + 95, (40, 40, 48))
    cv.ellipse(x1 - 60, y0 + 240, x1 - 18, y0 + 285, (40, 40, 48))
    # stern eyes looking left, at the cookie
    for ex in (735, 800):
        cv.ellipse(ex - 20, y0 + 55, ex + 20, y0 + 95,
                   WHITE, outline=INK, ow=3)
        cv.ellipse(ex - 16, y0 + 68, ex - 2, y0 + 82, INK)
    # angry eyebrows
    cv.line(715, y0 + 38, 757, y0 + 52, INK, 5)
    cv.line(822, y0 + 52, 780, y0 + 38, INK, 5)
    # flat disapproving mouth
    cv.line(748, y0 + 122, 812, y0 + 122, INK, 5)
    # arm holding the flashlight, pointing left at the cookie
    cv.line(x0 + 12, y0 + 255, x0 - 60, y0 + 205, (160, 190, 205), 24)
    cv.line(x0 + 12, y0 + 255, x0 - 60, y0 + 205, MILK_WHITE, 16)
    # hand gripping the flashlight
    cv.ellipse(x0 - 78, y0 + 182, x0 - 46, y0 + 214, MILK_WHITE,
               outline=(160, 190, 205), ow=3)
    # flashlight, lens to the left
    cv.rrect(x0 - 122, y0 + 178, x0 - 62, y0 + 222, 10, (35, 40, 48),
             outline=(90, 100, 115), ow=3)
    cv.ellipse(x0 - 130, y0 + 182, x0 - 116, y0 + 218,
               (255, 246, 210), outline=(200, 190, 140), ow=3)


def draw_beam(cv):
    """Flashlight beam cone: from the lens (left of the carton) to the
    cookie. Narrow at the lens, wide where it hits the cookie."""
    cv.polygon([(588, 678), (588, 702), (448, 780), (448, 560)],
               (255, 238, 165), alpha=95)
    cv.polygon([(588, 684), (588, 696), (448, 730), (448, 610)],
               (255, 248, 210), alpha=120)
    cv.circle(588, 690, 26, (255, 250, 220), alpha=110)
    cv.circle(588, 690, 16, (255, 250, 220), alpha=160)


def draw_glow(cv):
    """Soft radial glows: fridge bulb (top) and flashlight pool."""
    for r, a in ((300, 14), (220, 22), (150, 34), (95, 55)):
        cv.circle(512, 40, r, (255, 244, 200), alpha=a)
    for r, a in ((190, 30), (140, 55), (95, 85)):
        cv.circle(330, 640, r, (255, 238, 170), alpha=a)


def draw_frost(cv):
    """A few frost specks on the back wall (fixed positions)."""
    for x, y, r in ((90, 420, 4), (950, 380, 5), (520, 180, 4),
                    (880, 480, 3), (120, 700, 4), (940, 640, 4),
                    (600, 120, 3), (250, 480, 3)):
        cv.circle(x, y, r, (200, 230, 245))


def draw_vignette(cv):
    """Darken the edges so the lit middle stage pops."""
    for i in range(60):
        a = int(150 * (i / 60) ** 2)
        if a <= 0:
            continue
        cv.span_blend(i, i, W - i, DARK, a)              # top ring
        cv.span_blend(H - 1 - i, i, W - i, DARK, a)      # bottom ring
        for y in range(i + 1, H - 1 - i):
            cv.span_blend(y, i, i + 1, DARK, a)          # left ring
            cv.span_blend(y, W - 1 - i, W - i, DARK, a)  # right ring


def build_image():
    cv = Canvas()
    # vertical gradient background
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(NAVY_TOP[i] + (NAVY_BOT[i] - NAVY_TOP[i]) * t)
                  for i in range(3))
        cv.span(y, 0, W, c)
    # fridge wall panels
    cv.rect(70, 0, 74, H, WALL_LINE)
    cv.rect(954, 0, 958, H, WALL_LINE)
    # bulb housing + bulb, top centre
    cv.rrect(462, 18, 562, 62, 12, (60, 80, 95))
    cv.ellipse(472, 30, 552, 110, BULB, outline=(200, 180, 120), ow=4)
    draw_clock(cv)
    draw_eggs(cv)
    draw_pickle_jar(cv)
    draw_shelf(cv, 315)
    draw_shelf(cv, 905)
    draw_beam(cv)
    draw_cookie(cv)
    draw_milk(cv)
    draw_cheese(cv)
    draw_jam(cv)
    draw_ketchup(cv)
    draw_frost(cv)
    draw_glow(cv)
    draw_vignette(cv)
    return cv.px


# --- PNG encoder (stdlib only) -----------------------------------------
def _chunk(tag, data):
    return (struct.pack(">I", len(data)) + tag + data +
            struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))


def write_png(px, path):
    rows = []
    for y in range(H):
        row = px[y * W * 3:(y + 1) * W * 3]
        filt = bytearray(3 * W)
        filt[0:3] = row[0:3]
        for i in range(3, 3 * W):
            filt[i] = (row[i] - row[i - 3]) & 0xFF
        rows.append(b"\x01" + bytes(filt))
    comp = zlib.compress(b"".join(rows), 9)
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) +
           _chunk(b"IDAT", comp) + _chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, OUT_NAME)
    px = build_image()
    size = write_png(px, path)
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print(f"wrote {path} {W}x{H} {size} bytes sha256={sha}")
    assert size <= 1_048_576, "image over 1 MiB"
    return 0


if __name__ == "__main__":
    sys.exit(main())
