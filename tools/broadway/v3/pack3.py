"""Broadway v3: pack the rigged symbols' renders (art/blender/renders3/<ID>/<clip>/####.png, 552 px over 14 units,
lit by the one lighting rig) into the sheets the game plays, and the flat icons from the rest pose.

  python tools/broadway/v3/pack3.py <ID,ID..|all>

Sheets: frontend/assets/sym/d16|d24|d32/<ID>_<clip>.webp + manifest.json entries (as tools/blender/pack_frames.py:
each clip cropped to the union box of its frames). The gold record also becomes its five metal tiers (M bronze, M2
silver, M3 gold as drawn, M4 platinum, M5 diamond: tools/broadway/record_tiers.py's recolour). Clips a symbol no
longer has (the old 'multi' of everything but the record) are taken out of the manifest and their files deleted.
Flat icons: frontend/assets/flat/<ID>.webp from art/sym_<ID>/lit.png (the rest pose lit) with the overlays its rest
pose has on (a scatter's neon, bulbs and tubes), 400 px (the scatters 800).
Then run tools/broadway/make_phone_sheets.py for the d8 phone sheets.
"""
import glob, json, math, os, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "tools", "blender"))
sys.path.insert(0, os.path.join(ROOT, "tools", "broadway"))
import rigs                                     # noqa: E402
from pack_frames import dehaze, resize         # noqa: E402
from record_tiers import recolour, RAMPS       # noqa: E402

REN = os.path.join(ROOT, "art", "blender", "renders3")
OUT = os.path.join(ROOT, "frontend", "assets", "sym")
FLAT = os.path.join(ROOT, "frontend", "assets", "flat")
ART = os.path.join(ROOT, "art")
FRAME_UNITS, FPS = 14.0, 30
DENS = (1.6, 2.4, 3.2)
FLAT_SIZE = {"BS": 800, "ES": 800}


def frames_of(sid, clip, stops=None):
    fs = [dehaze(Image.open(f).convert("RGBA")) for f in sorted(glob.glob(os.path.join(REN, sid, clip, "*.png")))]
    return [recolour(im, stops) for im in fs] if stops else fs


def pack(job):
    name, sid, stops = job
    sp = rigs.SPECS[sid]
    entry = {"icon": [10.0, 10.0], "clips": {}, "sheets": {}}
    totals = {f"d{round(d * 10)}": 0 for d in DENS}
    for c in sp.clips:
        fs = frames_of(sid, c, stops)
        if not fs:
            return name, None, f"{name}: no {c} renders"
        S = fs[0].size[0]
        u = S / FRAME_UNITS
        alpha = np.zeros((S, S), bool)
        for im in fs:
            alpha |= np.asarray(im.getchannel("A")) > 0
        ys, xs = np.nonzero(alpha)
        x0, x1, y0, y1 = max(0, xs.min() - 4), min(S, xs.max() + 5), max(0, ys.min() - 4), min(S, ys.max() + 5)
        crops = [im.crop((x0, y0, x1, y1)) for im in fs]
        entry["clips"][c] = {"frames": len(fs), "fps": FPS, "loop": c == "idle",
                             "box": [round((x0 - S / 2) / u, 4), round((y0 - S / 2) / u, 4), round((x1 - x0) / u, 4),
                                     round((y1 - y0) / u, 4)]}
        for d in DENS:
            ppu = d * 10
            cw, ch = max(2, round((x1 - x0) / u * ppu)), max(2, round((y1 - y0) / u * ppu))
            dd = f"d{round(d * 10)}"
            os.makedirs(os.path.join(OUT, dd), exist_ok=True)
            n = len(fs)
            cols = max(1, min(n, math.ceil(math.sqrt(n * ch / cw))))
            while cols * cw > 4096:
                cols -= 1
            rows = math.ceil(n / cols)
            sheet = Image.new("RGBA", (cols * cw, rows * ch), (0, 0, 0, 0))
            for i, im in enumerate(crops):
                sheet.paste(resize(im, (cw, ch)), ((i % cols) * cw, (i // cols) * ch))
            path = os.path.join(OUT, dd, f"{name}_{c}.webp")
            sheet.save(path, "WEBP", quality=82, method=6)
            totals[dd] += os.path.getsize(path)
            entry["sheets"].setdefault(dd, {})[c] = {"w": cw, "h": ch, "cols": cols, "bytes": os.path.getsize(path)}
    return name, entry, f"{name}: " + " | ".join(f"{dd} {t / 1e6:.2f} MB" for dd, t in totals.items())


def flat_icon(sid):
    """the rest pose lit, with the overlays the rest pose has on, at the flat icon's size"""
    d = os.path.join(ART, f"sym_{sid}")
    im = Image.open(os.path.join(d, "lit.png")).convert("RGBA")
    sp = rigs.SPECS[sid]
    rest = sp.rest() if hasattr(sp, "rest") else {}
    for name, a in rest.get("ov", {}).items():
        ov = Image.open(os.path.join(d, f"ov_{name}.png")).convert("RGBA")
        if a < 1:
            ov.putalpha(ov.getchannel("A").point(lambda v: int(v * a + .5)))
        im = Image.alpha_composite(im, ov)
    size = FLAT_SIZE.get(sid, 400)
    return im.convert("RGBa").resize((size, size), Image.LANCZOS).convert("RGBA")


def main(ids):
    jobs = []
    for sid in ids:
        if sid == "M":
            jobs += [(t, "M", stops) for t, stops in RAMPS.items()]
        else:
            jobs.append((sid, sid, None))
    man_path = os.path.join(OUT, "manifest.json")
    packed = {}
    with ProcessPoolExecutor(max_workers=min(6, len(jobs))) as ex:
        for name, entry, note in ex.map(pack, jobs):
            print(note, flush=True)
            if entry:
                packed[name] = entry
    man = json.load(open(man_path)) if os.path.exists(man_path) else {"densities": [], "symbols": {}}
    man["densities"] = sorted(set(man.get("densities", [])) | set(DENS))
    for name, entry in packed.items():
        old = man["symbols"].get(name, {})
        # clips it no longer has: out of the manifest, their sheets deleted (every density, the phone's too)
        for c in set(old.get("clips", {})) - set(entry["clips"]):
            for dd in os.listdir(OUT):
                f = os.path.join(OUT, dd, f"{name}_{c}.webp")
                if os.path.isfile(f):
                    os.remove(f)
        if "d8" in old.get("sheets", {}):          # the phone sheets are rebuilt from d16 by make_phone_sheets.py
            entry["sheets"]["d8"] = {c: v for c, v in old["sheets"]["d8"].items() if c in entry["clips"]}
        man["symbols"][name] = entry
    json.dump(man, open(man_path, "w"), indent=1)
    print("->", man_path, "|", len(man["symbols"]), "symbols")
    os.makedirs(FLAT, exist_ok=True)
    for sid in ids:
        im = flat_icon(sid)
        if sid == "M":
            for t, stops in RAMPS.items():
                (recolour(im, stops) if stops else im).save(os.path.join(FLAT, t + ".webp"), "WEBP", quality=95,
                                                           alpha_quality=100, method=6)
        else:
            im.save(os.path.join(FLAT, sid + ".webp"), "WEBP", quality=95, alpha_quality=100, method=6)
    print("flat icons:", ", ".join(ids))


if __name__ == "__main__":
    main(list(rigs.SPECS) if sys.argv[1] == "all" else sys.argv[1].split(","))
