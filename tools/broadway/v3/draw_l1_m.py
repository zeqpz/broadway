"""Broadway v3: L1 (the Lucky Horseshoe) and M (the Gold Record) drawn by code, in the symbols' hand-inked flat style
(the image account ran dry on 2026-12-07, and both are geometric enough to draw better by hand anyway): warm brush
ink with a slight wobble and swell, flat unlit paint only. -> art/sym_L1/gen_code.png, art/sym_M/gen_code.png
Then: python tools/broadway/v3/flatten.py L1 gen_code.png  (and M)
"""
import math, os, random
import numpy as np
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
K = 4
S = 1024 * K
INK = (28, 20, 17, 255)
R = random.Random(11)


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) + (255,)


GOLD, GOLD_D, NAVY, RED, CREAM, STEEL = (hexc("#f0b23a"), hexc("#b8791f"), hexc("#1d2547"), hexc("#c3322a"),
                                         hexc("#f4e7c9"), hexc("#aeb8c2"))


def wob(pts, a=1.6, smooth=True):
    """A hand's wobble: low-frequency offsets along the contour (not per-point noise)."""
    n = len(pts)
    ph = [R.uniform(0, 6.3) for _ in range(3)]
    out = []
    for i, (x, y) in enumerate(pts):
        t = i / n * 2 * math.pi
        o = sum(math.sin(t * (2 + k * 3) + ph[k]) for k in range(3)) / 3 * a
        out.append((x + o, y + o * .7))
    return out


def stroke(d, pts, w, closed=True, col=INK):
    pts = [(x * K, y * K) for x, y in pts] if max(abs(p[0]) for p in pts) < 2000 else pts
    seq = pts + [pts[0]] if closed else pts
    d.line(seq, fill=col, width=int(w * K), joint="curve")
    r = w * K / 2
    for x, y in (seq[:: max(1, len(seq) // 400)] if closed else [seq[0], seq[-1]]):
        d.ellipse((x - r, y - r, x + r, y + r), fill=col)


def fill(d, pts, col):
    d.polygon([(x * K, y * K) for x, y in pts], fill=col)


def ell(cx, cy, rx, ry, a0, a1, n=240):
    return [(cx + rx * math.cos(math.radians(a)), cy + ry * math.sin(math.radians(a)))
            for a in np.linspace(a0, a1, n)]


def save(im, sid):
    im = im.resize((1024, 1024), Image.LANCZOS)
    d = os.path.join(ROOT, "art", f"sym_{sid}")
    os.makedirs(d, exist_ok=True)
    im.save(os.path.join(d, "gen_code.png"))
    print("->", d)


def horseshoe():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = 512, 548
    a0, a1 = -58, 238                       # open at the top
    outer = ell(cx, cy, 352, 392, a0, a1)
    inner = ell(cx, cy, 186, 226, a1 - 2, a0 + 2)
    # the heels: squared, a little flared
    shape = wob(outer + inner, 1.4)              # the heels cut square across
    fill(d, shape, GOLD)
    # the groove (fullering) round the middle, with the nail holes in it
    mid_o, mid_i = ell(cx, cy, 282, 322, a0 + 6, a1 - 6), ell(cx, cy, 258, 298, a1 - 6, a0 + 6)
    groove = wob(mid_o + mid_i, 1.0)
    fill(d, groove, GOLD_D)
    stroke(d, groove, 5)
    for a in (-30, 8, 46, 134, 172, 210):
        t = math.radians(a)
        x, y = cx + 270 * math.cos(t), cy + 310 * math.sin(t)
        tx, ty = -math.sin(t), math.cos(t)          # along the shoe
        nx, ny = math.cos(t), math.sin(t)
        hw, hh = 26, 15
        pts = [(x + tx * hw + nx * hh, y + ty * hw + ny * hh), (x - tx * hw + nx * hh, y - ty * hw + ny * hh),
               (x - tx * hw - nx * hh, y - ty * hw - ny * hh), (x + tx * hw - nx * hh, y + ty * hw - ny * hh)]
        fill(d, pts, NAVY)
        stroke(d, pts, 6)
    stroke(d, shape, 13)
    save(im, "L1")


def record():
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cx, cy = 512, 512
    disc = wob(ell(cx, cy, 448, 448, 0, 360, 400)[:-1], 1.2)
    fill(d, disc, GOLD)
    for r, w in ((370, 6), (300, 7)):            # groove rings, hand-drawn: not quite round
        ring = wob(ell(cx + R.uniform(-2, 2), cy + R.uniform(-2, 2), r, r * R.uniform(.99, 1.01), 0, 360, 360)[:-1], 1.0)
        stroke(d, ring, w)
    # the run-out band between the grooves and the label: a darker gold
    band_o = ell(cx, cy, 238, 238, 0, 360, 300)[:-1]
    fill(d, band_o, GOLD_D)
    stroke(d, wob(band_o, .8), 6)
    label = wob(ell(cx, cy, 196, 196, 0, 360, 300)[:-1], .8)
    fill(d, label, RED)
    stroke(d, label, 9)
    # a thin cream ring printed on the label's edge, broken like a real label print
    for a0 in (12, 132, 252):
        stroke(d, ell(cx, cy, 170, 170, a0, a0 + 96, 80), 9, closed=False, col=CREAM)
    hole = ell(cx, cy, 20, 20, 0, 360, 60)[:-1]
    fill(d, hole, NAVY)
    stroke(d, hole, 7)
    stroke(d, disc, 14)
    save(im, "M")


if __name__ == "__main__":
    horseshoe()
    record()
