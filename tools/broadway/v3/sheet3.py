"""QA contact sheets for v3 symbols (zoom-check every moving joint before calling a clip done).

  python tools/broadway/v3/sheet3.py <ID> layers           -> base | shade | light | lit (+ overlays) on the bar's dark
  python tools/broadway/v3/sheet3.py <ID> <clip> [every]   -> every k-th frame of renders3/<ID>/<clip>, numbered
  python tools/broadway/v3/sheet3.py <ID> crop <clip> x0,y0,x1,y1 [every]  -> the same frames cropped (552-px coords)
Writes into the scratchpad dir given by $SHEETS (default art/qa3/).
"""
import os, sys
from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ART = os.path.join(ROOT, "art")
OUT = os.environ.get("SHEETS", os.path.join(ART, "qa3"))
BG = (46, 30, 38)


def tile(ims, cols, cell, labels):
    rows = (len(ims) + cols - 1) // cols
    sh = Image.new("RGB", (cols * cell, rows * (cell + 16)), BG)
    d = ImageDraw.Draw(sh)
    for i, (im, lb) in enumerate(zip(ims, labels)):
        im = im.convert("RGBA")
        im.thumbnail((cell, cell), Image.LANCZOS)
        x, y = (i % cols) * cell, (i // cols) * (cell + 16)
        sh.paste(im, (x + (cell - im.width) // 2, y + 16 + (cell - im.height) // 2), im)
        d.text((x + 4, y + 2), lb, fill=(240, 220, 160))
    return sh


def main():
    sid, what = sys.argv[1], sys.argv[2]
    os.makedirs(OUT, exist_ok=True)
    d = os.path.join(ART, f"sym_{sid}")
    if what == "layers":
        names = ["base", "shade", "light", "lit"] + sorted(f[:-4] for f in os.listdir(d) if f.startswith("ov_"))
        ims = [Image.open(os.path.join(d, n + ".png")) for n in names]
        out = tile(ims, 3, 400, names)
    else:
        crop = None
        if what == "crop":
            clip, crop = sys.argv[3], tuple(int(v) for v in sys.argv[4].split(","))
            every = int(sys.argv[5]) if len(sys.argv) > 5 else 1
        else:
            clip = what
            every = int(sys.argv[3]) if len(sys.argv) > 3 else 1
        dd = os.path.join(ART, "blender", "renders3", sid, clip)
        fs = sorted(os.listdir(dd))[::every]
        ims = [Image.open(os.path.join(dd, f)) for f in fs]
        if crop:
            ims = [im.crop(crop) for im in ims]
        cell = 260 if not crop else min(300, max(160, crop[2] - crop[0]))
        out = tile(ims, 6, cell, [f"{clip} {f[:4]}" for f in fs])
        what = clip + ("_crop" if crop else "")
    p = os.path.join(OUT, f"{sid}_{what}.jpg")
    out.save(p, quality=88)
    print(p)


if __name__ == "__main__":
    main()
