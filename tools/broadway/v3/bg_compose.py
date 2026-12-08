"""Broadway v3, Gate 6d/6e/7 for the base-game ROOM: shade, light layers, composites and the runtime layers.

Inputs (made first, in this order):
  tools/broadway/v3/bg_flatten.py   -> art/bg_base_16x9/base.png (6b/6c unlit albedo) + masks/neon_*.png
  tools/broadway/v3/bg_relight.py   -> art/bg_base_16x9/render/<group>.png (Blender, the ONE rig; light without albedo)
Writes (art/bg_base_16x9/):
  shade.png              6d: the MULTIPLY layer - key (stage lamps, upper left, rig.json key.dir) and the warm bounce
                         fill, as painted steps: lit = 1 (the base colour exactly), half, the rig's cool violet shadow,
                         its darker core; each step edge softened and wobbled like a brushed edge (rig.json shadow)
  light_<id>.png         6e: one ADDITIVE (screen) layer per light, cropped to its own box, RGB on black
  layers.json            every layer: file, blend, build|runtime, box, rest opacity, what moves it; base/shade hashes
  composite_desktop.png  base x shade + the build-time light: the desktop plate (runtime light goes on top, live)
  composite_full.png     ... + every runtime layer at rest: the still plate for phones
  phone/plate_9x16.png   the upright phone plate: a 9:16 crop of composite_full (2160 x 3840 master)
  post.json              7: the one post settings file (sharpening, saturation) applied to the shipped plates
Ships (frontend/assets/):
  bonus_wall.webp (3840 x 2160 desktop plate), mobile/bg_landscape.webp (1920 x 1080), mobile/bg_portrait.webp
  (972 x 1728, 9:16), bg/*.webp (the runtime light layers, half size where soft) + bg/scene.json for bgscene.js.
usage: python tools/broadway/v3/bg_compose.py
"""
import hashlib, json, os, sys, time
import cv2
import numpy as np
from PIL import Image, ImageFilter, ImageEnhance
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import flatten as F

ROOT = F.ROOT
ART = os.path.join(ROOT, "art", "bg_base_16x9")
REN = os.path.join(ART, "render")
SRC4 = os.path.join(ROOT, "art", "broadway-src", "4k")
ASSETS = os.path.join(ROOT, "frontend", "assets")
BG = os.path.join(ASSETS, "bg")
W, H = 3840, 2160
K = W / 1536                       # painting px (1536 wide) -> 4K px
RIG = json.load(open(os.path.join(ROOT, "art", "lighting", "rig.json"), encoding="utf-8"))
SHADOW = np.array(RIG["shadow"]["rgb"], np.float32)
CORE = np.array(RIG["core"]["rgb"], np.float32)
FILL_RGB = np.array([0.55, 0.42, 0.36], np.float32)       # art/scene_map.yaml light.fill.rgb
TEAL = np.array(RIG["rim"]["rgb"], np.float32)
NEON = {"live_music": (0.25, 0.62, 1.0), "guitar": (1.0, 0.30, 0.62), "honky_tonk": (1.0, 0.70, 0.22),
        "boot": (1.0, 0.24, 0.20), "bar": (0.30, 0.95, 0.78)}
LAMP = {"lamp_pink": ((1.0, 0.31, 0.69), (77, 110), -24), "lamp_blue": ((0.31, 0.71, 1.0), (370, 110), 22)}
AMBER = np.array([1.0, 0.74, 0.32], np.float32)
# the sign that hangs behind the board throws less light round itself (the area behind the board stays the quietest
# and darkest of the three zones): its wide bloom, wall spill and floor sheen are scaled by this
QUIET = {"honky_tonk": 0.55}
BULB_HOT = np.array([1.0, 0.95, 0.80], np.float32)
# where things are (painting px, as tools/broadway/bg_layers_bw.py read them off the painting)
BULB_BAND = (66, 118, 0, 1536)
FOOT_BAND = (636, 676, 0, 430)
JUKE = (1426, 380, 1536, 626)
NICHE = (1150, 262, 1392, 470)
STAGE = (0, 60, 446, 700)
FLOOR_V = 600
PROPS = {"fans": [[232, 46, 124], [1296, 46, 124]], "cone": [70, 190, 310, 390], "glints": [1162, 286, 222, 124],
         "glint_rows": [0.1, 0.66], "steam": [1280, 424], "beam_len": 520,
         "records": [[0.40723, 0.28935, 0.0236], [0.50228, 0.28935, 0.0236], [0.59668, 0.28935, 0.0236]]}
SEED = 1997
POST = {"about": "Gate 7 post for the base-game room plates (bg_compose.py). One file; applied to the shipped plates only.",
        "unsharp": {"radius": 1.4, "percent": 45, "threshold": 2}, "saturation": 1.14, "contrast": 1.05}


# ---------------------------------------------------------------- helpers
def s2l(x):
    x = np.asarray(x, np.float32)
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def l2s(x):
    x = np.clip(np.asarray(x, np.float32), 0, 1)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def screen(a, b):
    return 1 - (1 - a) * (1 - b)


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def gauss(a, s):
    return cv2.GaussianBlur(a, (0, 0), s) if s > 0 else a


def to4k(a):
    return cv2.resize(a, (W, H), interpolation=cv2.INTER_CUBIC)


def read_group(g, rj):
    """A Blender light-group render: 16-bit sRGB (Standard) -> linear light, the render's exposure undone, at 4K."""
    a = cv2.imread(os.path.join(REN, g + ".png"), cv2.IMREAD_UNCHANGED)
    a = a[..., ::-1].astype(np.float32) / 65535
    lin = s2l(a) * (2.0 ** -rj["exposure"])
    return np.clip(gauss(to4k(lin), 1.2), 0, None)


def px(v):
    return int(round(v * K))


def sha(path):
    return hashlib.sha1(open(path, "rb").read()).hexdigest()[:16]


def lowfreq(shape, sigma, seed):
    rng = np.random.default_rng(seed)
    n = rng.standard_normal((shape[0] // 8, shape[1] // 8)).astype(np.float32)
    n = gauss(n, sigma / 8)
    n /= max(1e-6, np.abs(n).max())
    return cv2.resize(n, (shape[1], shape[0]), interpolation=cv2.INTER_CUBIC)


def write(path, im):
    for _ in range(5):
        try:
            im.save(path)
            return
        except OSError:
            time.sleep(.5)
    im.save(path)


def save_webp(arr, path, q=86, half=False):
    im = Image.fromarray((np.clip(arr, 0, 1) * 255 + .5).astype(np.uint8), "RGB")
    if half:
        im = im.resize((max(1, im.width // 2), max(1, im.height // 2)), Image.LANCZOS)
    for _ in range(5):
        try:
            im.save(path, "WEBP", quality=q, method=6)
            return im.size
        except OSError:
            time.sleep(.5)
    im.save(path, "WEBP", quality=q, method=6)
    return im.size


# ---------------------------------------------------------------- the layers
LAYERS = []          # (id, rgb crop float, box px, meta)


def add_layer(lid, full, meta, thresh=1.5 / 255, pad=6):
    """Crop a full-frame additive layer to where it adds light; keep it as a layer."""
    m = full.max(-1) > thresh
    if not m.any():
        print("  (empty layer)", lid)
        return None
    ys, xs = np.nonzero(m)
    x0, y0 = max(0, xs.min() - pad), max(0, ys.min() - pad)
    x1, y1 = min(W, xs.max() + 1 + pad), min(H, ys.max() + 1 + pad)
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    crop = np.ascontiguousarray(full[y0:y1, x0:x1])
    LAYERS.append((lid, crop, (x0, y0, x1 - x0, y1 - y0), meta))
    write(os.path.join(ART, f"light_{lid}.png"), Image.fromarray((np.clip(crop, 0, 1) * 255 + .5).astype(np.uint8), "RGB"))
    print(f"  light_{lid}: box {x1 - x0}x{y1 - y0} at {x0},{y0}  ({meta['when']})")
    return (x0, y0, x1 - x0, y1 - y0)


def glow(mask, col, sizes):
    """Bloom of a light-emitting shape: (sigma px, gain) pairs, screened together."""
    acc = np.zeros(mask.shape + (3,), np.float32)
    m = mask.astype(np.float32)
    for s, g in sizes:
        acc = screen(acc, np.clip(gauss(m, s)[..., None] * np.asarray(col, np.float32) * g, 0, 1))
    return acc


def window(x0, y0, x1, y1, soft=140):
    """A soft-edged rectangle (4K px): where a light layer is allowed to live (bounce light is faint everywhere)."""
    xs = np.arange(W, dtype=np.float32)
    ys = np.arange(H, dtype=np.float32)
    wx = smooth(x0 - soft, x0 + soft, xs) * (1 - smooth(x1 - soft, x1 + soft, xs)) if x0 > 0 else 1 - smooth(x1 - soft, x1 + soft, xs)
    if x1 >= W:
        wx = smooth(x0 - soft, x0 + soft, xs)
    wy = smooth(y0 - soft, y0 + soft, ys) * (1 - smooth(y1 - soft, y1 + soft, ys)) if y0 > 0 else 1 - smooth(y1 - soft, y1 + soft, ys)
    if y1 >= H:
        wy = smooth(y0 - soft, y0 + soft, ys) if y0 > 0 else np.ones(H, np.float32)
    return (wy[:, None] * wx[None, :]).astype(np.float32)


def lit_unlit_diff():
    lit = np.asarray(Image.open(os.path.join(SRC4, "bg_v1.png")).convert("RGB")).astype(np.int16)
    unl = np.asarray(Image.open(os.path.join(SRC4, "bg_unlit_v1.png")).convert("RGB")).astype(np.int16)
    return np.abs(lit - unl).max(-1)


def round_lights(band, rinfo, lens_px):
    """Bulbs in a band: the plate's own pale round glass areas (bg_flatten regions: light, grey, about 45 px across at
    4K, filling their box); a bulb drawn as a ring and a core counts once. Each bulb's glass is a disc on it."""
    v0, v1, u0, u1 = [px(v) for v in band]
    cands = []
    for a in rinfo["areas"]:
        x0, y0, x1, y1 = a["bbox"]
        w_, h_ = x1 - x0, y1 - y0
        if not (y0 >= v0 - 15 and y1 <= v1 + 15 and x0 >= u0 and x1 <= u1 and 300 <= a["area"] <= 2400
                and 22 <= w_ <= 62 and 22 <= h_ <= 62 and a["area"] / (w_ * h_) > 0.5):
            continue
        lab = F.srgb_to_lab(np.array(a["rgb"]))
        if lab[0] < 55 or np.hypot(lab[1], lab[2]) > 16:
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(abs(cx - px(lx)) < 36 * K and abs(cy - px(ly)) < 32 * K for lx, ly in lens_px):
            continue
        if any(abs(cx - c[0]) < 30 and abs(cy - c[1]) < 30 for c in cands):
            continue
        cands.append((cx, cy))
    cands.sort()
    yy, xx = np.ogrid[:H, :W]
    return [(cx, cy, (yy - cy) ** 2 + (xx - cx) ** 2 <= 23.5 ** 2) for cx, cy in cands]


def checks(base_s, regions, rinfo, rj, lj):
    """Gate 6 numbers for the room plate (art/bg_base_16x9): 6b flat paint, palette share; 6c islands; 6d/6e rig and
    layer marks. (The palette share is measured against the bible's swatches; a room has dark woods the symbol
    palette does not list, so it is reported, not gated.)"""
    out = {}
    lab = F.srgb_to_lab(base_s[::2, ::2]).astype(np.float32)
    reg = regions[::2, ::2]
    inner = ndi.binary_erosion(reg > 0, iterations=3)
    big = [r["id"] for r in rinfo["areas"] if r["area"] > 4000]
    Lr = lab[..., 0]
    sd = ndi.standard_deviation(Lr, labels=np.where(inner, reg, 0), index=big)
    sd = np.asarray(sd)[np.isfinite(sd)]
    out["6b_flat_paint_L_std_p99"] = round(float(np.percentile(sd, 99)), 3)          # 0 = every area one paint
    out["6b_areas_with_gradient"] = int((sd > 1.0).sum())
    rng = np.random.default_rng(SEED)
    smp = lab.reshape(-1, 3)[rng.integers(0, lab.shape[0] * lab.shape[1], 60000)]
    pal = F.PAL_LAB.astype(np.float32)
    best = np.min(np.stack([F.de2000(smp, p[None]) for p in pal], -1), -1)
    out["6b_share_within_dE10_of_bible"] = round(float((best <= 10).mean()), 3)
    sizes = np.bincount(regions.ravel())[1:]
    out["6c_stray_islands_lt_160px"] = int(((sizes > 0) & (sizes < 160)).sum())
    out["6c_paints"] = len(rinfo["paints"])
    kd = np.array(rj["key_dir"], float)
    out["6d_key_dir_equals_rig"] = bool(np.allclose(kd, RIG["key"]["dir"]))
    out["6d_shade_from"] = "render/key.png + render/fill.png (relight.blend)"
    out["6e_every_layer_marked"] = all(l.get("when") in ("build", "runtime") for l in lj["layers"])
    out["6e_runtime_layers"] = sum(1 for l in lj["layers"] if l.get("when") == "runtime")
    out["6e_build_layers"] = sum(1 for l in lj["layers"] if l.get("when") == "build" and l["step"] == "6e")
    return out


def main():
    t0 = time.time()
    os.makedirs(BG, exist_ok=True)
    os.makedirs(os.path.join(ART, "phone"), exist_ok=True)
    rj = json.load(open(os.path.join(REN, "relight.json")))
    base_s = np.asarray(Image.open(os.path.join(ART, "base.png")).convert("RGB")).astype(np.float32) / 255
    base_l = s2l(base_s)
    regions = np.asarray(Image.open(os.path.join(ART, "regions.png"))).astype(np.int32)
    rinfo = json.load(open(os.path.join(ART, "regions.json")))
    paint_of = np.zeros(regions.max() + 1, np.int32) - 1
    for r in rinfo["areas"]:
        paint_of[r["id"]] = r["paint"]

    # ================= 6d: the shade (multiply) from the key and the fill
    key = read_group("key", rj).mean(-1)
    fill = read_group("fill", rj).mean(-1)
    sv0, sv1, su0, su1 = px(STAGE[1]), px(STAGE[3]), px(STAGE[0]), px(STAGE[2])
    k_ref = float(np.percentile(key[sv0:sv1, su0:su1], 97))
    f_ref = float(np.percentile(fill, 99))
    kn = key / k_ref
    fn = np.clip(fill / f_ref, 0, 1)
    wob = lowfreq((H, W), RIG["shadow"]["wobble_scale"] * 40, SEED) * RIG["shadow"]["wobble"]
    kw = kn + wob
    half = SHADOW + (1 - SHADOW) * 0.55
    sw = RIG["shadow"]["softness"]
    a1 = smooth(0.16 - sw, 0.16 + sw, kw)[..., None]          # core -> shadow
    a2 = smooth(0.40 - sw * 1.4, 0.40 + sw * 1.4, kw)[..., None]   # shadow -> half light
    a3 = smooth(0.70 - sw * 1.8, 0.70 + sw * 1.8, kw)[..., None]   # half -> lit (the base colour exactly)
    shade = CORE + (SHADOW - CORE) * a1 + (half - SHADOW) * a2 + (1 - half) * a3
    shade = np.clip(shade + FILL_RGB[None, None] * (fn * 0.10)[..., None] * (1 - a3), 0, 1).astype(np.float32)
    write(os.path.join(ART, "shade.png"), Image.fromarray((shade * 255 + .5).astype(np.uint8), "RGB"))
    print(f"shade: key ref {k_ref:.4f}, lit {float((kw > .7).mean()) * 100:.0f}% half {float(((kw > .4) & (kw <= .7)).mean()) * 100:.0f}% "
          f"shadow {float(((kw > .16) & (kw <= .4)).mean()) * 100:.0f}% core {float((kw <= .16).mean()) * 100:.0f}%")
    plate = base_s * shade                                   # multiply (display space, as a painter's multiply layer)
    del key, kn, kw, a1, a2, a3, wob

    diff = lit_unlit_diff()
    lens_px = [LAMP[k][1] for k in LAMP]

    # ================= 6e: light layers
    # ---- the neon signs: hot tube core, bloom, and the light each throws on the wall round it (Blender)
    signs = []
    for name, col in NEON.items():
        m = np.asarray(Image.open(os.path.join(ART, "masks", f"neon_{name}.png"))) > 127
        c = np.array(col, np.float32)
        ys, xs = np.nonzero(m)
        y0, y1, x0, x1 = max(0, ys.min() - 420), min(H, ys.max() + 420), max(0, xs.min() - 420), min(W, xs.max() + 420)
        sub = m[y0:y1, x0:x1]
        core = gauss(sub.astype(np.float32), 1.1)[..., None] * (0.55 * c + 0.45)
        q = QUIET.get(name, 1.0)
        bloom = glow(sub, c, [(5, 1.25), (18, 0.85), (60, 0.42 * q), (150, 0.22 * q)])
        spill = read_group("neon_" + name, rj)[y0:y1, x0:x1]
        sref = float(np.percentile(spill.max(-1), 99.5)) or 1.0
        spill_s = l2s(base_l[y0:y1, x0:x1] * np.clip(spill / sref, 0, 1.5) * c * 1.1 * q)
        full = np.zeros((H, W, 3), np.float32)
        full[y0:y1, x0:x1] = screen(screen(core, bloom), spill_s)
        box = add_layer("neon_" + name, full, {"when": "runtime", "blend": "screen", "kind": "neon", "sign": name,
                                                "what": f"the {name.replace('_', ' ')} sign lit: tube core, bloom, its light on the wall",
                                                "moves": "hums; stutters now and then on its own clock; WallFX.surge blinks it"})
        signs.append((name, box, c, (xs.min() + xs.max()) / 2, xs.max() - xs.min()))
        del full
    # ---- a soft sheen on the wood floor under each sign (not a mirror): planks only, streaky, fading with distance
    floor_paints = set()
    rng = np.random.default_rng(SEED)
    for (u0, u1, v0, v1) in ((80, 520, 1800, 2150), (920, 1450, 1560, 2150), (2320, 2700, 1560, 2140), (3700, 3830, 1980, 2150)):
        for _ in range(240):
            r = regions[rng.integers(v0, v1), rng.integers(u0, u1)]
            if r > 0:
                floor_paints.add(int(paint_of[r]))
    floor = np.isin(paint_of[regions], list(floor_paints)) & (regions > 0)
    floor[:px(FLOOR_V) + 4] = False
    floor[:px(700), :px(446)] = False                         # (the riser)
    floor_f = gauss(floor.astype(np.float32), 1.0)
    plank = (0.72 + 0.28 * np.abs(lowfreq((8, W), 2.0, SEED + 3)))[4]   # streaks across x (boards catch it unevenly)
    yy = np.arange(H, dtype=np.float32)[:, None]
    for name, box, c, cx, wd in signs:
        sx = max(60.0, wd * 0.36)
        xs_ = np.arange(W, dtype=np.float32)[None, :]
        hx = np.exp(-0.5 * ((xs_ - cx) / sx) ** 2) * plank[None, :]
        vy = np.exp(-np.clip(yy - px(FLOOR_V), 0, None) / 520.0) * (yy > px(FLOOR_V))
        sh = (hx * vy * floor_f)[..., None] * c * 0.34 * QUIET.get(name, 1.0)
        add_layer("sheen_" + name, sh.astype(np.float32), {"when": "runtime", "blend": "screen", "kind": "sheen", "sign": name,
                                                          "what": "the sign's colour as a soft sheen on the floor boards (not a reflection)",
                                                          "moves": "follows its sign"})
    # ---- the party bulbs and the footlights: glass lit, a halo, in three chase groups
    for key_, band, n_g in (("bulbs", BULB_BAND, 3), ("foot", FOOT_BAND, 3)):
        found = round_lights(band, rinfo, lens_px)
        print(f"  {key_}: {len(found)} lights")
        for g in range(n_g):
            glass = np.zeros((H, W), bool)
            for j, (_, _, gm) in enumerate(found):
                if j % n_g == g:
                    glass |= gm
            lay = screen(gauss(glass.astype(np.float32), 0.8)[..., None] * BULB_HOT,
                         glow(glass, AMBER, [(6, 0.9), (20, 0.5), (48, 0.22)] if key_ == "bulbs" else [(7, 0.9), (24, 0.55), (70, 0.25)]))
            if key_ == "foot":                                   # each footlight warms the boards in front of the riser
                pool = np.zeros((H, W), np.float32)
                for j, (cx, cy, _) in enumerate(found):
                    if j % n_g == g:
                        cv2.ellipse(pool, (int(cx), int(px(700) + 60)), (int(26 * K), int(14 * K)), 0, 0, 360, 1.0, -1)
                pool = gauss(pool, 28) * floor_f
                lay = screen(lay, pool[..., None] * AMBER * 0.42)
            add_layer(f"{key_}_{g}", lay.astype(np.float32), {"when": "runtime", "blend": "screen", "kind": key_, "group": g,
                                                              "what": f"{'party bulbs' if key_ == 'bulbs' else 'footlights'}, chase group {g}",
                                                              "moves": "chase (one group dips at a time); WallFX.surge flashes them"})
    # ---- the two coloured stage lamps: the lens, and the pool of colour they lay on the stage (Blender)
    lamp_meta = {}
    for name, (col, (lx, ly), lean) in LAMP.items():
        c = np.array(col, np.float32)
        irr = read_group(name, rj)
        iref = float(np.percentile(irr.max(-1), 99.7)) or 1.0
        pool = l2s(base_l * np.clip(irr / iref, 0, 1.4) * c * 1.25) * window(0, 0, px(470), px(760), 160)[..., None]
        lens = np.zeros((H, W), bool)
        r = regions[px(ly), px(lx)]
        lens_r = (np.hypot(*np.ogrid[-px(ly):H - px(ly), -px(lx):W - px(lx)]) < 17 * K)
        lens |= lens_r
        lay = screen(pool, screen(gauss(lens.astype(np.float32), 1.2)[..., None] * (0.5 * c + 0.5), glow(lens, c, [(10, 0.9), (34, 0.5), (90, 0.25)])))
        box = add_layer("pool_" + name, lay.astype(np.float32), {"when": "runtime", "blend": "screen", "kind": "pool", "lamp": name,
                                                                "what": f"the {name.split('_')[1]} stage lamp: lens and its pool of colour on the stage",
                                                                "moves": "breathes slowly; swells with WallFX.surge"}, thresh=2.5 / 255)
        lamp_meta[name] = box
        del irr, pool
    # ---- the stage beams: a soft cone of each lamp's colour, drawn to be swung round its lens (2D: haze in the light)
    beams = []
    for name, (col, (lx, ly), lean) in LAMP.items():
        L = px(PROPS["beam_len"])
        half_ang = np.radians(13)
        wd = int(2 * (12 + L * np.tan(half_ang))) + 8
        yv = np.arange(L, dtype=np.float32)[:, None] + 1
        xv = np.arange(wd, dtype=np.float32)[None, :] - wd / 2
        hw = 12 + yv * np.tan(half_ang)
        across = np.exp(-2.4 * (xv / hw) ** 2)
        along = (1 - yv / L) ** 1.25 * smooth(0, 70, yv)
        ang = np.arctan2(xv, yv) / half_ang
        streak = 0.78 + 0.22 * np.cos(ang * 7.0 + 0.6) * np.cos(ang * 3.1 - 0.4)
        c = 0.62 * np.array(col, np.float32) + 0.38 * np.array([1.0, 0.94, 0.84], np.float32)
        img = (across * along * streak)[..., None] * c * 0.62
        fn_ = f"beam_{name}.webp"
        size = save_webp(img, os.path.join(BG, fn_), q=82, half=True)
        write(os.path.join(ART, f"light_beam_{name}.png"), Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8), "RGB"))
        beams.append({"id": "beam_" + name, "src": "bg/" + fn_, "lens": [round(px(lx) / W, 5), round(px(ly) / H, 5)],
                      "w": round(wd / W, 5), "h": round(L / H, 5), "deg": lean, "rgb": col})
        LAYERS.append(("beam_" + name, img, None, {"when": "runtime", "blend": "screen", "kind": "beam", "lamp": name,
                                                   "what": "the lamp's beam in the haze", "moves": "sways round the lens, swells and fades"}))
        print(f"  light_beam_{name}: {wd}x{L} (stored {size[0]}x{size[1]})")
    # ---- haze over the stage: soft drifting cloud the beams light up (2D)
    hz_boxes = []
    for i in range(2):
        hb = (0, px(60), px(470), px(560))                  # x, y, w, h
        n = np.zeros((hb[3], hb[2]), np.float32)
        for s, g in ((120, 0.55), (48, 0.3), (18, 0.15)):
            n += lowfreq((hb[3], hb[2]), s, SEED + 10 + i * 7 + s) * g
        n = np.clip(0.5 + n, 0, 1) ** 1.6
        ex = np.minimum(1, np.minimum(np.arange(hb[2]) / 220.0, (hb[2] - np.arange(hb[2])) / 260.0))[None, :]
        ey = np.minimum(1, np.minimum(np.arange(hb[3]) / 240.0, (hb[3] - np.arange(hb[3])) / 360.0))[:, None]
        hz = (n * smooth(0, 1, ex) * smooth(0, 1, ey))[..., None] * np.array([0.86, 0.80, 0.92], np.float32) * 0.30
        full = np.zeros((H, W, 3), np.float32)
        full[hb[1]:hb[1] + hb[3], hb[0]:hb[0] + hb[2]] = hz
        b = add_layer(f"haze_{i}", full, {"when": "runtime", "blend": "screen", "kind": "haze",
                                          "what": "haze over the stage, lit by the lamps", "moves": "drifts slowly"})
        hz_boxes.append(b)
        del full
    # ---- the jukebox: its tubes lit, three colours the page fades between
    jx0, jy0, jx1, jy1 = [px(v) for v in JUKE]
    jm = np.zeros((H, W), bool)
    jlab = F.srgb_to_lab(base_s[jy0:jy1, jx0:jx1])         # its tubes: the pale glass bands that light up in the lit painting
    jm[jy0:jy1, jx0:jx1] = (diff[jy0:jy1, jx0:jx1] > 60) & (jlab[..., 0] > 52) & (np.hypot(jlab[..., 1], jlab[..., 2]) < 34)
    jm = ndi.binary_opening(ndi.binary_closing(jm, iterations=2), iterations=1)
    for i, jc in enumerate(((1.0, 0.62, 0.18), (1.0, 0.30, 0.62), (0.30, 0.62, 1.0))):
        c = np.array(jc, np.float32)
        lay = screen(gauss(jm.astype(np.float32), 1.2)[..., None] * (0.42 * c + 0.12), glow(jm, c, [(8, 0.5), (26, 0.28), (70, 0.13)]))
        add_layer(f"juke_{i}", lay.astype(np.float32), {"when": "runtime", "blend": "screen", "kind": "juke", "group": i,
                                                        "what": f"the jukebox tubes lit, colour {i}", "moves": "the page cross-fades the three colours"})
    # ---- BUILD-TIME: the bar's teal back-shelf light (the rig's rim): the panel behind the bottles glows, the light
    #      falls on the shelves, the counter and the stools (Blender)
    nx0, ny0, nx1, ny1 = [px(v) for v in NICHE]
    panel = np.zeros((H, W), bool)
    pr = regions[ny0:ny1, nx0:nx1]
    lab_cols = np.array([r_["rgb"] for r_ in rinfo["paints"]], np.float32)
    plab = F.srgb_to_lab(lab_cols)
    teal_paint = (plab[:, 1] < -6) & (plab[:, 2] < 2) & (plab[:, 0] < 55)
    pp = paint_of[pr]
    panel[ny0:ny1, nx0:nx1] = (pr > 0) & teal_paint[np.clip(pp, 0, None)] & (pp >= 0)
    rim = read_group("rim_teal", rj)
    rref = float(np.percentile(rim.max(-1), 99.5)) or 1.0
    teal_l = screen(l2s(base_l * np.clip(rim / rref, 0, 1.4) * TEAL * 1.6) * window(px(1090), px(150), W, px(700), 120)[..., None],
                    screen(gauss(panel.astype(np.float32), 2)[..., None] * TEAL * 0.34,
                           glow(panel, TEAL, [(30, 0.30), (110, 0.20)])))
    add_layer("bar_teal", teal_l.astype(np.float32), {"when": "build", "blend": "screen", "kind": "rim",
                                                      "what": "the bar's teal back-shelf light (scene map rim): panel glow + its light on the bar",
                                                      "moves": "steady (baked into the plate)"}, thresh=2.0 / 255)
    del rim, teal_l

    # ================= composites
    def stack(img, when, rest):
        out = img.copy()
        for lid, crop, box, meta in LAYERS:
            if meta["when"] != when or box is None:
                continue
            x, y, w, h = box
            o = rest(meta)
            if o > 0:
                out[y:y + h, x:x + w] = screen(out[y:y + h, x:x + w], crop * o)
        return out

    desktop = stack(plate, "build", lambda m: 1.0)
    REST = {"neon": 1.0, "sheen": 1.0, "bulbs": 1.0, "foot": 1.0, "pool": 0.85, "haze": 0.55, "juke": None, "beam": 0.0}

    def rest(meta):
        if meta["kind"] == "juke":
            return 1.0 if meta["group"] == 0 else 0.0
        return REST.get(meta["kind"], 1.0)
    full = stack(desktop, "runtime", rest)
    # the beams at rest, on the phone plate: each cone rotated round its lens, screened in at 0.7
    for b in beams:
        img = next(c for lid, c, _, _ in LAYERS if lid == b["id"])
        hgt, wid = img.shape[:2]
        lx, ly = b["lens"][0] * W, b["lens"][1] * H
        M = cv2.getRotationMatrix2D((wid / 2, 0), -b["deg"], 1.0)
        M[0, 2] += lx - wid / 2
        M[1, 2] += ly
        warped = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderValue=0)
        full = screen(full, warped * 0.7)
    for nm, img in (("composite_desktop.png", desktop), ("composite_full.png", full)):
        write(os.path.join(ART, nm), Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8), "RGB"))

    # ================= 7: post, then the shipped plates
    json.dump(POST, open(os.path.join(ART, "post.json"), "w"), indent=1)

    def post(img):
        im = Image.fromarray((np.clip(img, 0, 1) * 255 + .5).astype(np.uint8), "RGB")
        im = ImageEnhance.Color(im).enhance(POST["saturation"])
        im = ImageEnhance.Contrast(im).enhance(POST["contrast"])
        u = POST["unsharp"]
        return im.filter(ImageFilter.UnsharpMask(radius=u["radius"], percent=u["percent"], threshold=u["threshold"]))
    dp, fp = post(desktop), post(full)
    for _ in range(5):
        try:
            dp.save(os.path.join(ASSETS, "bonus_wall.webp"), "WEBP", quality=90, method=6)
            break
        except OSError:
            time.sleep(.5)
    fp.resize((1920, 1080), Image.LANCZOS).save(os.path.join(ASSETS, "mobile", "bg_landscape.webp"), "WEBP", quality=86, method=6)
    cw = round(H * 9 / 16)
    cx0 = (W - cw) // 2
    crop = fp.crop((cx0, 0, cx0 + cw, H))
    write(os.path.join(ART, "phone", "plate_9x16_native.png"), crop)
    write(os.path.join(ART, "phone", "plate_9x16.png"), crop.resize((2160, 3840), Image.LANCZOS))
    crop.resize((972, 1728), Image.LANCZOS).save(os.path.join(ASSETS, "mobile", "bg_portrait.webp"), "WEBP", quality=86, method=6)

    # ================= the runtime layers for bgscene.js
    scene = {"size": [W, H], "about": "Broadway v3 room light layers (tools/broadway/v3/bg_compose.py). Boxes are shares of the plate.",
             "layers": [], "beams": beams, "props": {}}
    frac = lambda b: [round(b[0] / W, 5), round(b[1] / H, 5), round(b[2] / W, 5), round(b[3] / H, 5)]
    soft_half = {"sheen", "pool", "haze", "bulbs", "foot", "juke"}
    for lid, crop, box, meta in LAYERS:
        if meta["when"] != "runtime" or box is None:
            continue
        fn_ = f"{lid}.webp"
        size = save_webp(crop, os.path.join(BG, fn_), q=84, half=meta["kind"] in soft_half)
        e = {"id": lid, "src": "bg/" + fn_, "box": frac(box), "kind": meta["kind"], "stored": list(size)}
        for k_ in ("sign", "group", "lamp"):
            if k_ in meta:
                e[k_] = meta[k_]
        scene["layers"].append(e)
    P = PROPS
    scene["props"] = {"fans": [[round(px(x) / W, 5), round(px(y) / H, 5), round(px(r) / W, 5)] for x, y, r in P["fans"]],
                      "cone": [round(px(P["cone"][0]) / W, 5), round(px(P["cone"][1]) / H, 5), round(px(P["cone"][2]) / W, 5), round(px(P["cone"][3]) / H, 5)],
                      "glints": [round(px(P["glints"][0]) / W, 5), round(px(P["glints"][1]) / H, 5), round(px(P["glints"][2]) / W, 5), round(px(P["glints"][3]) / H, 5)],
                      "glint_rows": P["glint_rows"], "steam": [round(px(P["steam"][0]) / W, 5), round(px(P["steam"][1]) / H, 5)],
                      "records": P["records"]}
    scene["signs"] = [{"id": n, "cx": round(cx / W, 4)} for n, _, _, cx, _ in signs]
    json.dump(scene, open(os.path.join(BG, "scene.json"), "w"), indent=1)
    # stale files from the old bar layers
    keep = {os.path.basename(e["src"]) for e in scene["layers"]} | {os.path.basename(b["src"]) for b in beams} | {"scene.json"}
    for f in os.listdir(BG):
        if f not in keep:
            os.remove(os.path.join(BG, f))

    # ================= layers.json (6d/6e checks: every layer marked build or runtime; hashes)
    lj = {"asset": "bg_base_16x9", "size": [W, H], "rig": "art/lighting/rig.json", "scene_map": "art/scene_map.yaml",
          "key_dir": RIG["key"]["dir"], "light_direction": "key from the upper left (az 135, el 35): Blender spot along rig.json key.dir",
          "hashes": {"base.png": sha(os.path.join(ART, "base.png")), "shade.png": sha(os.path.join(ART, "shade.png"))},
          "order": "base x shade (multiply) -> build-time light (screen) = desktop plate; + runtime light (screen) = phone plate",
          "layers": [{"id": "base", "file": "base.png", "step": "6b/6c", "blend": "normal", "when": "build"},
                     {"id": "shade", "file": "shade.png", "step": "6d", "blend": "multiply", "when": "build",
                      "source": "render/key.png + render/fill.png (bg_relight.py, Cycles, white override = light without albedo)",
                      "steps": {"lit": 1.0, "half": [round(float(v), 3) for v in half], "shadow": RIG["shadow"]["rgb"], "core": RIG["core"]["rgb"]}}]}
    for lid, crop, box, meta in LAYERS:
        lj["layers"].append({"id": lid, "file": f"light_{lid}.png", "step": "6e", "blend": meta["blend"], "when": meta["when"],
                             "box_px": list(box) if box else None, "what": meta["what"], "moves": meta["moves"],
                             "ships_as": None if meta["when"] == "build" else f"frontend/assets/bg/{lid}.webp"})
    lj["post"] = "post.json"
    lj["checks"] = checks(base_s, regions, rinfo, rj, lj)
    json.dump(lj, open(os.path.join(ART, "layers.json"), "w"), indent=1)
    print("checks:", json.dumps(lj["checks"]))
    tot = sum(os.path.getsize(os.path.join(BG, f)) for f in os.listdir(BG))
    print(f"runtime layers: {len(scene['layers'])} + {len(beams)} beams, {tot / 1024:.0f} KB in frontend/assets/bg/")
    print(f"bonus_wall.webp {os.path.getsize(os.path.join(ASSETS, 'bonus_wall.webp')) / 1024:.0f} KB; done in {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
