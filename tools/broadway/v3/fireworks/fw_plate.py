"""The Xtreme rooftop without its painted fireworks, and the masks the live show is composited through.

The rooftop painting (frontend/assets/bonus_wall_xtreme.webp, 3840x2160) had three flat cartoon bursts painted into its
sky. The live show (fw_sim.py) replaces them, so they come out of the plate here: the sky is a flat vertical gradient
(row std ~1 level, a hair warmer on the right near the horizon), so each painted burst is filled back with the gradient
model sky(y, x) = lerp(left edge's row colour, right edge's, x / W). The spires of the middle tower stand inside the
gold burst's box: there only the gold strokes are taken out (their navy, ink and red lamps stay).

Writes (art/fireworks/):
  plate_painted.png   the plate as it was (kept once, never overwritten)
  plate_clean.png     the plate without the painted bursts (full size) -> also frontend/assets/bonus_wall_xtreme.webp
  sky.png             where the sky shows (1 = open sky, 0 = buildings, roofs, the bridge's steel), at the show's size
  water.png           the river between the far shore and the roof wall, at the show's size
  geom.json           the show's frame (size, the share of the plate it covers) and the river's shore line
Run: uv run --no-project --with pillow --with numpy --with scipy python tools/broadway/v3/fireworks/fw_plate.py
"""
import json, os
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
ART = os.path.join(ROOT, "art", "fireworks")
PLATE = os.path.join(ROOT, "frontend", "assets", "bonus_wall_xtreme.webp")
SHOW_W, SHOW_H = 1920, 720          # the show's frame: half the plate's size, its top two thirds (sky + river)
FW_TOP = 740                        # (full size) the painted bursts all lie above this row
SPIRES = (1640, 380, 1830, 600)     # (full size) the middle tower's spires and lamps, inside the gold burst's box
TOWER = (1290, 590, 2030, 760)      # (full size) the tower's top storeys: no burst came down this far, left as painted
RIVER_X = (880, 2960)
LAMPS = [(1690, 408), (1752, 431)]  # (full size) the spires' red aircraft lamps: never touched
SHORE = 1152                        # (full size) the far shore: the skyline stands in the water here               # (full size) the river shows between the stage's hut and the bar's


def sky_model(im):
    H, W, _ = im.shape
    L = np.median(im[:, 8:150], axis=1)
    R = np.median(im[:, W - 150:W - 8], axis=1)
    x = np.linspace(0, 1, W)[None, :, None]
    return L[:, None, :] * (1 - x) + R[:, None, :] * x   # H x W x 3


def main():
    os.makedirs(ART, exist_ok=True)
    painted = os.path.join(ART, "plate_painted.png")
    if not os.path.exists(painted):
        Image.open(PLATE).convert("RGB").save(painted)
    im = np.asarray(Image.open(painted).convert("RGB")).astype(np.float32)
    H, W, _ = im.shape
    sky = sky_model(im)
    dev = np.abs(im - sky).sum(-1)

    # the painted bursts: anything off the gradient above FW_TOP ...
    fw = dev > 6                      # (the sky's own noise is ~1 level: this takes the bursts' faint halos too)
    fw[FW_TOP:] = False
    tx0, ty0, tx1, ty1 = TOWER
    fw[ty0:ty1, tx0:tx1] = False
    # ... but at the spires only the gold strokes (warm and bright), never the navy, the ink or the red lamps
    x0, y0, x1, y1 = SPIRES
    r, g, b = im[y0:y1, x0:x1, 0], im[y0:y1, x0:x1, 1], im[y0:y1, x0:x1, 2]
    gold = (r > 140) & (g > 95) & (b < r * .8)
    fw[y0:y1, x0:x1] = gold
    # each stroke's soft edge too
    fw = ndi.binary_dilation(fw, iterations=4)
    fw[y0:y1, x0:x1] &= ndi.binary_dilation(gold, iterations=4)
    fw[ty0:ty1, tx0:tx1] = False
    yy, xx = np.mgrid[0:H, 0:W]
    for lx, ly in LAMPS:
        fw[(xx - lx) ** 2 + (yy - ly) ** 2 < 22 ** 2] = False
    clean = im.copy()
    clean[fw] = sky[fw]
    out = Image.fromarray(np.clip(clean + .5, 0, 255).astype(np.uint8))
    out.save(os.path.join(ART, "plate_clean.png"))
    out.save(PLATE, quality=92, method=6)
    print("painted bursts removed:", int(fw.sum()), "px")

    # open sky: violet paint (red well over green: the buildings are navy, green at or over red), not a lamp,
    # connected to the top edge, above the far shore
    R, G, B = clean[..., 0], clean[..., 1], clean[..., 2]
    open_ = (R > G * 1.12) & (B > G * 1.3) & (clean.max(-1) < 205)
    open_[SHORE:] = False
    lab, _ = ndi.label(open_)
    top = np.unique(lab[0][lab[0] > 0])
    skym = ndi.binary_closing(np.isin(lab, top), iterations=2).astype(np.float32)
    skym[SHORE:] = 0
    skym[:80] = 1                       # (nothing stands this high: the top edge's specks are the painting's)
    # the show's frame: the plate's top 2/3 at half size; the matte antialiased by the downsample
    crop = int(SHOW_H * 2)
    sk = Image.fromarray((skym[:crop] * 255).astype(np.uint8)).resize((SHOW_W, SHOW_H), Image.LANCZOS)
    sk.save(os.path.join(ART, "sky.png"))

    # the river: dark blue-violet paint below the far shore, above the roof wall (no lamps, no wood, no brick)
    hsv = np.asarray(Image.fromarray(clean.astype(np.uint8)).convert("HSV")).astype(np.float32)
    hue, sat, val = hsv[..., 0] * 360 / 255, hsv[..., 1] / 255, hsv[..., 2] / 255
    band = np.zeros((H, W), bool)
    band[SHORE:1420, RIVER_X[0]:RIVER_X[1]] = True
    water = band & (hue > 215) & (hue < 300) & (val < .62) & (sat > .18) & (skym < .5)
    water = ndi.binary_opening(water, iterations=2)
    rows = water.mean(1)
    shore = int(np.argmax(rows > .25))        # the first row the river fills a quarter of
    wt = Image.fromarray((water[:crop] * 255).astype(np.uint8)).resize((SHOW_W, SHOW_H), Image.LANCZOS)
    wt.save(os.path.join(ART, "water.png"))
    geom = {"show": [SHOW_W, SHOW_H], "plate": [W, H], "covers": [1.0, crop / H], "shore_y": shore / 2,
            "river_rows": [int(np.argmax(rows > .05)) / 2, int(H - np.argmax(rows[::-1] > .05)) / 2]}
    json.dump(geom, open(os.path.join(ART, "geom.json"), "w"), indent=1)
    print("sky open share (show frame):", round(float(np.asarray(sk).mean() / 255), 3), "| geom", geom)


if __name__ == "__main__":
    main()
