"""Broadway v3: the small effect sprites the symbol clips throw (notes, twinkles, confetti, dust, crumbs, sauce, hay,
strings, splinters, bolts, rhinestones), drawn here in the same hand-inked flat style as the symbols - warm brush ink
with a little wobble, flat unlit paint - plus the LIGHT sprites (soft glows, rays) that are light layers, not art.

-> art/fx3/<name>.png (256 px RGBA, straight alpha)
usage: python tools/broadway/v3/fx3.py
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
OUT = os.path.join(ROOT, "art", "fx3")
S = 256
K = 4                    # drawn at 4x, then reduced (smooth ink)
INK = (28, 20, 17, 255)
R = random.Random(7)


def hexc(h, a=255):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def wob(pts, amt=1.2):
    return [(x + R.uniform(-amt, amt) * K, y + R.uniform(-amt, amt) * K) for x, y in pts]


def canvas():
    im = Image.new("RGBA", (S * K, S * K), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def poly(d, pts, fill, w=9):
    pts = [(x * K, y * K) for x, y in pts]
    pts = wob(pts)
    d.polygon(pts, fill=fill)
    d.line(pts + [pts[0]], fill=INK, width=int(w * K), joint="curve")
    for x, y in pts:                                         # round the joints like a brush
        r = w * K / 2
        d.ellipse((x - r, y - r, x + r, y + r), fill=INK)
    d.polygon([(x, y) for x, y in pts], fill=fill)          # repaint the fill over the inner half of the line


def ellipse(d, box, fill, w=9):
    x0, y0, x1, y1 = [v * K for v in box]
    d.ellipse((x0, y0, x1, y1), fill=INK)
    i = w * K * .5
    d.ellipse((x0 + i, y0 + i, x1 - i, y1 - i), fill=fill)


def save(im, name):
    im = im.resize((S, S), Image.LANCZOS)
    os.makedirs(OUT, exist_ok=True)
    im.save(os.path.join(OUT, name + ".png"))


def circle_pts(cx, cy, r, n=28, jit=0.0):
    return [(cx + math.cos(2 * math.pi * i / n) * r * (1 + R.uniform(-jit, jit)),
             cy + math.sin(2 * math.pi * i / n) * r * (1 + R.uniform(-jit, jit))) for i in range(n)]


def note(name, col, beamed=False):
    im, d = canvas()
    if beamed:
        ellipse(d, (34, 168, 104, 222), col)
        ellipse(d, (140, 146, 210, 200), col)
        poly(d, [(92, 190), (104, 190), (104, 50), (92, 50)], col, 7)
        poly(d, [(198, 168), (210, 168), (210, 30), (198, 30)], col, 7)
        poly(d, [(92, 50), (210, 28), (210, 62), (92, 84)], col, 8)
    else:
        ellipse(d, (54, 160, 138, 224), col)
        poly(d, [(124, 190), (138, 190), (138, 36), (124, 36)], col, 7)
        poly(d, [(138, 36), (190, 74), (196, 118), (176, 96), (138, 82)], col, 8)
    save(im, name)


def twinkle(name, col, n=4, inner=.26):
    im, d = canvas()
    pts = []
    for i in range(n * 2):
        a = -math.pi / 2 + i * math.pi / n
        r = 112 if i % 2 == 0 else 112 * inner
        pts.append((128 + math.cos(a) * r, 128 + math.sin(a) * r))
    poly(d, pts, col, 8)
    save(im, name)


def star5(name, col):
    twinkle(name, col, 5, .46)


def puff(name, col):
    im, d = canvas()
    blobs = [(80, 150, 58), (128, 118, 66), (178, 150, 56), (128, 170, 62), (60, 178, 40), (196, 182, 38)]
    for cx, cy, r in blobs:                                   # ink first (outline of the union), then the paint
        pts = circle_pts(cx, cy, r + 5, jit=.03)
        d.polygon([(x * K, y * K) for x, y in pts], fill=INK)
    for cx, cy, r in blobs:
        pts = circle_pts(cx, cy, r - 2, jit=.03)
        d.polygon([(x * K, y * K) for x, y in pts], fill=col)
    save(im, name)


def rect_bit(name, col, w=70, h=34, ang=20):
    im, d = canvas()
    a = math.radians(ang)
    pts = [(-w, -h), (w, -h), (w, h), (-w, h)]
    pts = [(128 + x * math.cos(a) - y * math.sin(a), 128 + x * math.sin(a) + y * math.cos(a)) for x, y in pts]
    poly(d, pts, col, 8)
    save(im, name)


def droplet(name, col):
    im, d = canvas()
    pts = [(128, 26)] + [(128 + math.sin(t) * 70, 168 - math.cos(t) * 70) for t in np.linspace(.35, 2 * math.pi - .35, 26)]
    poly(d, pts, col, 8)
    save(im, name)


def crumb(name, col):
    im, d = canvas()
    poly(d, circle_pts(128, 128, 80, n=11, jit=.28), col, 9)
    save(im, name)


def flame(name, outer, inner):
    im, d = canvas()
    def shape(s, dy=0):
        return [(128 + x * s, 136 + (y + dy) * s) for x, y in
                [(0, -118), (34, -60), (70, -40), (84, 10), (62, 70), (0, 100), (-62, 70), (-84, 10), (-60, -30),
                 (-40, -10), (-30, -70)]]
    poly(d, shape(1.0), outer, 9)
    poly(d, shape(.55, 40), inner, 6)
    save(im, name)


def hay(name, col):
    im, d = canvas()
    for i in range(3):
        y = 100 + i * 26
        poly(d, [(30, y + R.uniform(-6, 6)), (226, y - 18 + R.uniform(-6, 6)), (226, y - 6), (30, y + 12)], col, 6)
    save(im, name)


def curl(name, col):
    """A snapped string curling away: a steel spiral line."""
    im, d = canvas()
    pts = [(128 + math.cos(t) * (14 + t * 13), 128 + math.sin(t) * (14 + t * 13)) for t in np.linspace(0, 7.2, 60)]
    pts = [(x * K, y * K) for x, y in pts]
    d.line(pts, fill=INK, width=14 * K, joint="curve")
    d.line(pts, fill=col, width=6 * K, joint="curve")
    save(im, name)


def splinter(name, col):
    im, d = canvas()
    poly(d, [(30, 150), (110, 108), (226, 92), (150, 140), (60, 170)], col, 8)
    save(im, name)


def bolt(name, col):
    """A hex nut (the bull's bolts and springs)."""
    im, d = canvas()
    poly(d, circle_pts(128, 128, 84, n=6), col, 9)
    ellipse(d, (96, 96, 160, 160), hexc("#1d2547"), 8)
    save(im, name)


def spring(name, col):
    im, d = canvas()
    pts = [(40 + t * 22, 128 + math.sin(t * math.pi) * 52) for t in np.linspace(0, 8, 90)]
    pts = [(x * K, y * K) for x, y in pts]
    d.line(pts, fill=INK, width=18 * K, joint="curve")
    d.line(pts, fill=col, width=8 * K, joint="curve")
    save(im, name)


def chip(name, col):
    """A rhinestone: a cut gem seen from the top."""
    im, d = canvas()
    poly(d, [(128, 30), (214, 110), (128, 226), (42, 110)], col, 9)
    poly(d, [(128, 74), (172, 110), (128, 160), (84, 110)], hexc("#fbf8f0"), 6)
    save(im, name)


def petal(name, col):
    im, d = canvas()
    pts = [(128 + math.sin(t) * 64 * (1 - .25 * math.cos(t)), 128 - math.cos(t) * 100) for t in np.linspace(0, 2 * math.pi, 30)]
    poly(d, pts, col, 8)
    save(im, name)


def bubble(name, col):
    """A jukebox-tube bubble: inked ring, pale fill, one white catch-light."""
    im, d = canvas()
    ellipse(d, (58, 58, 198, 198), col, 10)
    ellipse(d, (88, 80, 124, 112), hexc("#ffffff"), 0.1)
    save(im, name)


def glint(name, rgb, ratio=.16):
    """A light sprite: a thin soft streak (a shine sweeping across metal, a star's glint)."""
    y, x = np.mgrid[0:S, 0:S]
    u = (x - S / 2 + .5) / (S / 2)
    v = (y - S / 2 + .5) / (S / 2 * ratio)
    a = np.clip(1 - np.hypot(u, v), 0, 1) ** 1.6
    im = np.zeros((S, S, 4))
    im[..., :3] = np.array(rgb) / 255
    im[..., 3] = a
    Image.fromarray((im * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(OUT, name + ".png"))


def soft(name, rgb, falloff=2.2, core=.0):
    """A light sprite: soft round glow, no ink (a light layer). Alpha carries the light."""
    y, x = np.mgrid[0:S, 0:S]
    r = np.hypot(x - S / 2 + .5, y - S / 2 + .5) / (S / 2)
    a = np.clip(1 - r, 0, 1) ** falloff
    if core:
        a = np.maximum(a, np.clip(1 - r / core, 0, 1) ** .6)
    im = np.zeros((S, S, 4))
    im[..., :3] = np.array(rgb) / 255
    im[..., 3] = a
    Image.fromarray((im * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(OUT, name + ".png"))


def rays(name, rgb, n=12, width=.34):
    """Turning rays behind a bonus symbol (a light layer): n soft wedges, fading outward."""
    Sx = 512
    y, x = np.mgrid[0:Sx, 0:Sx]
    dx, dy = x - Sx / 2 + .5, y - Sx / 2 + .5
    r = np.hypot(dx, dy) / (Sx / 2)
    th = np.arctan2(dy, dx)
    w = (np.cos(th * n) * .5 + .5)
    wedge = np.clip((w - (1 - width)) / width, 0, 1) ** 1.5
    a = wedge * np.clip(1 - r, 0, 1) ** 1.3 * np.clip(r / .25, 0, 1)
    im = np.zeros((Sx, Sx, 4))
    im[..., :3] = np.array(rgb) / 255
    im[..., 3] = a
    Image.fromarray((im * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(OUT, name + ".png"))


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    cream, gold, pink, blue = hexc("#f4e7c9"), hexc("#f0b23a"), hexc("#ff4fa0"), hexc("#35b2ff")
    note("note", cream); note("note2", cream, beamed=True); note("note_gold", gold)
    twinkle("twinkle", hexc("#fbf8f0")); twinkle("twinkle_gold", gold); star5("star", gold); star5("star_pink", pink)
    puff("puff", cream); puff("steam", hexc("#e9eef2"))
    rect_bit("confetti_pink", pink); rect_bit("confetti_gold", gold, ang=-30); rect_bit("confetti_blue", blue, ang=60)
    droplet("sauce", hexc("#e8401c")); crumb("crumb", hexc("#d4542a")); crumb("crumb_bread", hexc("#e9c98f"))
    flame("flame", hexc("#ff8a24"), hexc("#ffd34a"))
    hay("hay", hexc("#e0b65a")); curl("string", hexc("#cfd6dd")); splinter("splinter", hexc("#94562c"))
    bolt("nut", hexc("#aeb8c2")); spring("spring", hexc("#aeb8c2")); chip("rhinestone", hexc("#bfeee9"))
    petal("petal", hexc("#ff7eb6")); rect_bit("pickle", hexc("#86ad3c"), 50, 50, 0)
    twinkle("spark_gold", gold, 4, .18)
    bubble("bubble", hexc("#ffe3a6")); bubble("bubble_blue", hexc("#bfe8ff"))
    glint("glint", (255, 250, 236))
    soft("glow_gold", (255, 196, 90), 2.0); soft("glow_pink", (255, 79, 160), 1.8); soft("glow_blue", (53, 178, 255), 1.8)
    soft("glow_white", (255, 246, 230), 2.4, core=.12); soft("glow_red", (255, 70, 50), 1.8)
    rays("rays_gold", (255, 205, 110)); rays("rays_pink", (255, 110, 190), 10); rays("rays_blue", (90, 190, 255), 14, .3)
    print("fx3 ->", OUT, len(os.listdir(OUT)), "files")
