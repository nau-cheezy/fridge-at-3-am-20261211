#!/usr/bin/env python3
"""One Image: The Fridge at 3 A.M.

Draws a single 1024x1024 PNG of the inside of a fridge at 3 a.m.:
a cookie is sneaking off with a midnight snack when the milk carton
catches it red-handed in the beam of a flashlight.

Everything is drawn with Pillow primitives -- no external images,
no network, no randomness -- so every run writes the same bytes.

Writes to $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
"""

import hashlib
import os
import sys

from PIL import Image, ImageDraw, ImageFont

W = H = 1024
OUT_NAME = "entry.png"

# --- palette: cold fridge blues, warm cookie + flashlight beam --------
NAVY_TOP = (13, 43, 61)
NAVY_BOT = (6, 20, 32)
WALL_LINE = (38, 84, 108)
SHELF_GLASS = (150, 205, 225)
SHELF_EDGE = (210, 240, 248)
BULB = (255, 244, 200)
BEAM = (255, 238, 170)
COOKIE = (214, 164, 96)
COOKIE_DARK = (176, 124, 62)
CHIP = (74, 48, 28)
MILK_WHITE = (240, 246, 248)
MILK_BLUE = (52, 120, 180)
MILK_CAP = (38, 90, 150)
INK = (24, 32, 40)
WHITE = (255, 255, 255)
RED = (214, 58, 48)


def font(size):
    """Bundled Pillow font (deterministic, no system font needed)."""
    try:
        return ImageFont.load_default(size)
    except TypeError:  # very old Pillow without sized default font
        return ImageFont.load_default()


def vgrad(base, top, bottom):
    """Vertical gradient image."""
    img = Image.new("RGB", (W, H))
    px = img.load()
    for y in range(H):
        t = y / (H - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        for x in range(W):
            px[x, y] = c
    return img


def glow_layer():
    """Soft radial glows: fridge bulb (top) and flashlight pool."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # bulb halo, top centre (soft, not ringed)
    for r, a in ((300, 14), (220, 22), (150, 34), (95, 55)):
        d.ellipse([512 - r, 40 - r, 512 + r, 40 + r],
                  fill=(255, 244, 200, a))
    # flashlight pool on the cookie (left-centre)
    for r, a in ((190, 30), (140, 55), (95, 85)):
        d.ellipse([330 - r, 640 - r, 330 + r, 640 + r],
                  fill=(255, 238, 170, a))
    return ov


def beam_layer():
    """Flashlight beam cone: from the lens (left of the carton) to the
    cookie. Narrow at the lens, wide where it hits the cookie."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    # outer cone
    d.polygon([(588, 678), (588, 702), (448, 780), (448, 560)],
              fill=(255, 238, 165, 95))
    # hot core of the beam
    d.polygon([(588, 684), (588, 696), (448, 730), (448, 610)],
              fill=(255, 248, 210, 120))
    # bright flare at the lens itself
    for r, a in ((26, 110), (16, 160)):
        d.ellipse([588 - r, 690 - r, 588 + r, 690 + r],
                  fill=(255, 250, 220, a))
    return ov


def draw_shelf(d, y):
    """One glass shelf across the fridge."""
    d.rectangle([70, y, 954, y + 14], fill=(120, 175, 200))
    d.rectangle([70, y, 954, y + 5], fill=SHELF_GLASS)
    d.line([70, y + 14, 954, y + 14], fill=SHELF_EDGE, width=2)


def draw_clock(d):
    """Little round clock on the back wall: hands at 3:00."""
    cx, cy, r = 150, 130, 52
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(235, 242, 246),
              outline=(120, 150, 165), width=5)
    d.ellipse([cx - 5, cy - 5, cx + 5, cy + 5], fill=INK)
    # hour hand -> 3 o'clock, minute hand -> 12
    d.line([cx, cy, cx + 30, cy], fill=INK, width=7)
    d.line([cx, cy, cx, cy - 32], fill=INK, width=5)
    for ang in (0, 90, 180, 270):
        import math
        x = cx + int(40 * math.cos(math.radians(ang)))
        y = cy + int(40 * math.sin(math.radians(ang)))
        d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=INK)


def draw_eggs(d):
    """Row of eggs in a carton on the top shelf, one peeking."""
    # carton
    d.rounded_rectangle([120, 250, 330, 305], radius=10,
                        fill=(200, 220, 230), outline=(150, 180, 195), width=3)
    for i, x in enumerate((150, 195, 240, 285)):
        d.ellipse([x, 205, x + 34, 255], fill=(250, 248, 240),
                  outline=(200, 200, 195), width=2)
    # the middle egg is awake and watching
    d.ellipse([228, 218, 238, 228], fill=INK)
    d.ellipse([252, 218, 262, 228], fill=INK)
    d.arc([232, 232, 258, 248], 10, 170, fill=INK, width=3)


def draw_pickle_jar(d):
    """Pickle jar on the top shelf, lid on, pickles inside."""
    d.rounded_rectangle([700, 165, 830, 300], radius=18,
                        fill=(170, 210, 190, 255), outline=(110, 150, 125),
                        width=4)
    d.rounded_rectangle([700, 165, 830, 200], radius=12,
                        fill=(90, 130, 90))
    for x, y, h in ((720, 215, 70), (755, 210, 80), (790, 218, 68)):
        d.rounded_rectangle([x, y, x + 26, y + h], radius=13,
                            fill=(96, 160, 70), outline=(60, 110, 45),
                            width=3)
        d.ellipse([x + 8, y + 12, x + 18, y + 22], fill=(60, 110, 45))


def draw_cheese(d):
    """Cheese wedge with holes, bottom shelf."""
    d.polygon([(120, 880), (300, 880), (300, 800), (120, 845)],
              fill=(250, 205, 80), outline=(200, 150, 40), width=4)
    d.polygon([(120, 845), (300, 800), (300, 880), (120, 880)],
              fill=(245, 190, 60))
    for x, y, r in ((180, 855, 12), (240, 848, 9), (210, 868, 7)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=(215, 160, 45))


def draw_jam(d):
    """Small jam jar on the bottom shelf, between cheese and ketchup."""
    d.rounded_rectangle([560, 815, 650, 905], radius=14,
                        fill=(190, 60, 90), outline=(130, 35, 60), width=4)
    d.rounded_rectangle([568, 800, 642, 822], radius=8,
                        fill=(230, 210, 120))
    d.rectangle([566, 840, 644, 872], fill=(250, 248, 240))
    d.ellipse([592, 846, 604, 858], fill=INK)
    d.ellipse([612, 846, 624, 858], fill=INK)
    d.arc([598, 856, 622, 870], 10, 170, fill=INK, width=3)


def draw_ketchup(d):
    """Ketchup bottle, bottom shelf right."""
    d.rounded_rectangle([860, 780, 920, 905], radius=16,
                        fill=(200, 40, 35), outline=(140, 25, 25), width=4)
    d.polygon([(878, 780), (902, 780), (896, 735), (884, 735)],
              fill=(200, 40, 35), outline=(140, 25, 25), width=3)
    d.rectangle([880, 722, 900, 738], fill=(250, 250, 250))
    d.rectangle([866, 815, 914, 860], fill=(250, 248, 240))
    d.ellipse([884, 822, 896, 834], fill=INK)
    d.ellipse([898, 822, 910, 834], fill=INK)


def draw_cookie(d):
    """The thief: a round cookie sneaking left, sack over its shoulder,
    caught mid-step in the flashlight beam."""
    cx, cy, r = 330, 640, 118
    # shadow
    d.ellipse([cx - 105, cy + 118, cx + 105, cy + 148],
              fill=(4, 14, 22))
    # legs mid-sneak (one forward, one back, tiptoe)
    d.line([cx - 35, cy + 95, cx - 55, cy + 150], fill=COOKIE_DARK, width=16)
    d.line([cx + 30, cy + 95, cx + 70, cy + 140], fill=COOKIE_DARK, width=16)
    d.ellipse([cx - 72, cy + 142, cx - 38, cy + 158], fill=COOKIE_DARK)
    d.ellipse([cx + 55, cy + 132, cx + 89, cy + 148], fill=COOKIE_DARK)
    # sack slung over the shoulder, lumpy with stolen snacks --
    # big enough to read at thumbnail size, sticking out past the body
    d.polygon([(cx + 55, cy - 75), (cx + 165, cy - 130), (cx + 195, cy - 35),
               (cx + 105, cy + 15)], fill=(196, 164, 110),
              outline=(140, 110, 60), width=4)
    d.line([cx + 55, cy - 75, cx + 165, cy - 130], fill=(140, 110, 60),
           width=5)
    # tied neck of the sack
    d.polygon([(cx + 158, cy - 138), (cx + 178, cy - 158),
               (cx + 192, cy - 128), (cx + 168, cy - 118)],
              fill=(140, 110, 60))
    d.ellipse([cx + 148, cy - 118, cx + 168, cy - 98], fill=(214, 164, 96))
    d.ellipse([cx + 172, cy - 104, cx + 192, cy - 84], fill=(214, 164, 96))
    d.ellipse([cx + 160, cy - 78, cx + 176, cy - 62], fill=(120, 90, 45))
    # arm reaching back to hold the sack
    d.line([cx + 75, cy + 10, cx + 130, cy - 70], fill=COOKIE_DARK, width=14)
    # other arm stretched forward, frozen
    d.line([cx - 95, cy + 20, cx - 150, cy - 10], fill=COOKIE_DARK, width=14)
    d.ellipse([cx - 162, cy - 22, cx - 138, cy + 2], fill=COOKIE_DARK)
    # body
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=COOKIE,
              outline=COOKIE_DARK, width=6)
    # chocolate chips
    for x, y, cr in ((-70, -55, 14), (45, -75, 12), (80, 20, 13),
                     (-45, 55, 12), (15, 70, 11), (-85, 10, 10)):
        d.ellipse([cx + x - cr, cy + y - cr, cx + x + cr, cy + y + cr],
                  fill=CHIP)
    # crumbs falling from the sack
    for x, y, cr in ((505, 650, 7), (525, 685, 5), (485, 700, 6)):
        d.ellipse([x - cr, y - cr, x + cr, y + cr], fill=COOKIE_DARK)
    # wide scared eyes looking right, at the milk
    for ex in (-42, 38):
        d.ellipse([cx + ex - 22, cy - 45, cx + ex + 22, cy - 1],
                  fill=WHITE, outline=INK, width=3)
        d.ellipse([cx + ex + 2, cy - 32, cx + ex + 18, cy - 16], fill=INK)
    # nervous eyebrows
    d.line([cx - 66, cy - 62, cx - 20, cy - 52], fill=INK, width=5)
    d.line([cx + 16, cy - 52, cx + 62, cy - 62], fill=INK, width=5)
    # small open mouth: a caught "o"
    d.ellipse([cx - 14, cy + 38, cx + 14, cy + 66], fill=(120, 40, 35),
              outline=INK, width=3)
    # sweat drop
    d.polygon([(cx - 95, cy - 95), (cx - 83, cy - 72), (cx - 107, cy - 72)],
              fill=(170, 220, 245))
    d.ellipse([cx - 107, cy - 80, cx - 83, cy - 60], fill=(170, 220, 245))
    # big red "!" above the cookie: CAUGHT
    f = font(150)
    d.text((cx - 28, cy - r - 150), "!", font=f, fill=RED,
           stroke_width=4, stroke_fill=(120, 20, 15))


def draw_milk(d):
    """The guard: a milk carton holding a flashlight, beam on the cookie."""
    x0, y0, x1, y1 = 700, 480, 860, 830
    # shadow
    d.ellipse([x0 - 15, y1 - 8, x1 + 15, y1 + 22], fill=(4, 14, 22))
    # carton body
    d.rounded_rectangle([x0, y0, x1, y1], radius=10, fill=MILK_WHITE,
                        outline=(160, 190, 205), width=4)
    # gable top
    d.polygon([(x0, y0), (x1, y0), (x1 - 18, y0 - 55), (x0 + 18, y0 - 55)],
              fill=MILK_WHITE, outline=(160, 190, 205), width=4)
    d.line([x0 + 18, y0 - 55, x1 - 18, y0 - 55], fill=MILK_CAP, width=6)
    # cap
    d.rounded_rectangle([x0 + 55, y0 - 78, x1 - 55, y0 - 52], radius=8,
                        fill=MILK_CAP)
    # blue band + MILK label
    d.rectangle([x0, y0 + 150, x1, y0 + 215], fill=MILK_BLUE)
    f = font(46)
    d.text((x0 + 40, y0 + 158), "MILK", font=f, fill=WHITE)
    # cow spots
    d.ellipse([x0 + 18, y0 + 60, x0 + 55, y0 + 95], fill=(40, 40, 48))
    d.ellipse([x1 - 60, y0 + 240, x1 - 18, y0 + 285], fill=(40, 40, 48))
    # stern eyes looking left, at the cookie
    for ex in (735, 800):
        d.ellipse([ex - 20, y0 + 55, ex + 20, y0 + 95], fill=WHITE,
                  outline=INK, width=3)
        d.ellipse([ex - 16, y0 + 68, ex - 2, y0 + 82], fill=INK)
    # angry eyebrows
    d.line([715, y0 + 38, 757, y0 + 52], fill=INK, width=5)
    d.line([822, y0 + 52, 780, y0 + 38], fill=INK, width=5)
    # flat disapproving mouth
    d.line([748, y0 + 122, 812, y0 + 122], fill=INK, width=5)
    # arm holding the flashlight, pointing left at the cookie
    d.line([x0 + 12, y0 + 255, x0 - 60, y0 + 205], fill=(160, 190, 205),
           width=24)
    d.line([x0 + 12, y0 + 255, x0 - 60, y0 + 205], fill=MILK_WHITE,
           width=16)
    # hand gripping the flashlight
    d.ellipse([x0 - 78, y0 + 182, x0 - 46, y0 + 214], fill=MILK_WHITE,
              outline=(160, 190, 205), width=3)
    # flashlight, lens to the left
    d.rounded_rectangle([x0 - 122, y0 + 178, x0 - 62, y0 + 222], radius=10,
                        fill=(35, 40, 48), outline=(90, 100, 115), width=3)
    d.ellipse([x0 - 130, y0 + 182, x0 - 116, y0 + 218],
              fill=(255, 246, 210), outline=(200, 190, 140), width=3)


def draw_frost(d):
    """A few frost specks on the back wall (fixed positions)."""
    for x, y, r in ((90, 420, 4), (950, 380, 5), (520, 180, 4),
                    (880, 480, 3), (120, 700, 4), (940, 640, 4),
                    (600, 120, 3), (250, 480, 3)):
        d.ellipse([x - r, y - r, x + r, y + r], fill=(200, 230, 245))


def draw_vignette(img):
    """Darken the edges so the lit middle stage pops."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for i in range(60):
        a = int(150 * (i / 60) ** 2)
        d.rectangle([i, i, W - 1 - i, H - 1 - i], outline=(2, 8, 14, a))
    return Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")


def build_image():
    img = vgrad(None, NAVY_TOP, NAVY_BOT)
    # fridge wall panels
    d = ImageDraw.Draw(img)
    d.line([70, 0, 70, H], fill=WALL_LINE, width=4)
    d.line([954, 0, 954, H], fill=WALL_LINE, width=4)
    # bulb housing + bulb, top centre
    d.rounded_rectangle([462, 18, 562, 62], radius=12, fill=(60, 80, 95))
    d.ellipse([472, 30, 552, 110], fill=BULB, outline=(200, 180, 120),
              width=4)
    draw_clock(d)
    draw_eggs(d)
    draw_pickle_jar(d)
    draw_shelf(d, 315)
    draw_shelf(d, 905)
    img = Image.alpha_composite(img.convert("RGBA"), beam_layer())
    d = ImageDraw.Draw(img)
    draw_cookie(d)
    draw_milk(d)
    draw_cheese(d)
    draw_jam(d)
    draw_ketchup(d)
    draw_frost(d)
    img = Image.alpha_composite(img.convert("RGBA"), glow_layer())
    img = draw_vignette(img)
    return img


def main():
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, OUT_NAME)
    img = build_image()
    img.save(path, format="PNG", optimize=True)
    size = os.path.getsize(path)
    sha = hashlib.sha256(open(path, "rb").read()).hexdigest()
    print(f"wrote {path} {img.size[0]}x{img.size[1]} {size} bytes sha256={sha}")
    assert img.size[0] <= 1024 and img.size[1] <= 1024, "image too large"
    assert size <= 1_048_576, "image over 1 MiB"
    return 0


if __name__ == "__main__":
    sys.exit(main())
