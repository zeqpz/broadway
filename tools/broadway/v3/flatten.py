"""Broadway v3, Gate 6b/6c: turn a generated symbol into its UNLIT base and run the inpaint and edge pass.

  art/sym_<ID>/<pick>.png  ->  art/sym_<ID>/base.png (1024 RGBA, straight alpha, lossless; the unlit albedo)
                               art/sym_<ID>/mask.png (the cleaned alpha)
                               art/sym_<ID>/regions.png (16-bit label map: 0 = empty, 1 = ink, 2.. = flat areas)
                               art/sym_<ID>/regions.json (each area: ink colour, palette name, dE, area, bbox, centroid)

How: the warm-black brush ink is found by lightness; every area the ink encloses is ONE flat colour (its median,
snapped to the nearest palette ink when close) - so any shading the model slipped in is gone by construction, and the
art is on the palette. An area holding two clearly different paints with no ink between (a neon tube's white core) is
split by a 2-means test. The ink keeps its anti-aliasing: near the ink, each pixel is re-mixed from its area's flat
colour and the ink by how dark it was. Edge pass: alpha islands under ISLAND px dropped, holes filled, the outer
edge's colour is the ink (no light fringe from the old background), alpha steps smoothed by one px.

usage: python tools/broadway/v3/flatten.py <ID> <pick file name, e.g. gen_a0.png>
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ART = os.path.join(ROOT, "art")
PAL = json.load(open(os.path.join(ART, "style_lock", "palette.json"), encoding="utf-8"))
RIG = json.load(open(os.path.join(ART, "lighting", "rig.json"), encoding="utf-8"))
INK_HEX = RIG["ink"]["hex"]
INK_L = 30.0          # Lab L under which a low-chroma opaque pixel is ink (dark brown hair is not ink)
INK_C = 20.0          # ... its chroma at most this; anything under INK_L2 is ink whatever its chroma
INK_L2 = 17.0
ISLAND = 90           # px: alpha islands smaller than this are dropped
MIN_AREA = 14         # px: areas smaller than this are folded into the ink
SNAP_DE = 3.5         # an area this close to a palette ink becomes exactly that ink (else it keeps its own median: snapping further shifted skin tones)
SPLIT_DE = 26.0       # two clusters inside one area further apart than this are two paints


def hex_rgb(h):
    h = h.lstrip("#")
    return np.array([int(h[i:i + 2], 16) for i in (0, 2, 4)], float) / 255


def srgb_to_lab(rgb):
    rgb = np.asarray(rgb, float)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = lin @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 216 / 24389, np.cbrt(xyz), (24389 / 27 * xyz + 16) / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)


def de2000(a, b):
    """CIEDE2000 between Lab arrays (broadcast)."""
    L1, a1, b1 = a[..., 0], a[..., 1], a[..., 2]
    L2, a2, b2 = b[..., 0], b[..., 1], b[..., 2]
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cb = (C1 + C2) / 2
    G = 0.5 * (1 - np.sqrt(Cb ** 7 / (Cb ** 7 + 25 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p, h2p = np.degrees(np.arctan2(b1, a1p)) % 360, np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dhp = h2p - h1p
    dhp = np.where(np.abs(dhp) > 180, dhp - 360 * np.sign(dhp), dhp)
    dhp = np.where(C1p * C2p == 0, 0, dhp)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dhp / 2))
    Lbp, Cbp = (L1 + L2) / 2, (C1p + C2p) / 2
    hbp = np.where(np.abs(h1p - h2p) > 180, (h1p + h2p + 360) / 2, (h1p + h2p) / 2)
    hbp = np.where(C1p * C2p == 0, h1p + h2p, hbp)
    T = (1 - 0.17 * np.cos(np.radians(hbp - 30)) + 0.24 * np.cos(np.radians(2 * hbp))
         + 0.32 * np.cos(np.radians(3 * hbp + 6)) - 0.20 * np.cos(np.radians(4 * hbp - 63)))
    dth = 30 * np.exp(-((hbp - 275) / 25) ** 2)
    Rc = 2 * np.sqrt(Cbp ** 7 / (Cbp ** 7 + 25 ** 7))
    Sl = 1 + 0.015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    Sc, Sh = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    Rt = -np.sin(np.radians(2 * dth)) * Rc
    return np.sqrt((dLp / Sl) ** 2 + (dCp / Sc) ** 2 + (dHp / Sh) ** 2 + Rt * (dCp / Sc) * (dHp / Sh))


PAL_ALL = PAL["core"] + PAL["extended"]
PAL_RGB = np.array([hex_rgb(p["hex"]) for p in PAL_ALL])
PAL_LAB = srgb_to_lab(PAL_RGB)


def nearest_ink(lab):
    d = de2000(lab[None, :], PAL_LAB)
    i = int(np.argmin(d))
    return i, float(d[i])


def clean_alpha(a):
    """Binary-ish silhouette: drop islands, fill holes; keep a 1 px soft edge."""
    solid = a > 0.5
    lab, n = ndi.label(solid)
    if n:
        sizes = ndi.sum(solid, lab, range(1, n + 1))
        keep = np.isin(lab, 1 + np.nonzero(sizes >= ISLAND)[0])
    else:
        keep = solid
    keep = ndi.binary_fill_holes(keep)
    # soft edge: the original alpha only where it borders the kept shape
    edge = ndi.binary_dilation(keep, iterations=1) & ~keep
    out = keep.astype(float)
    out[edge] = np.clip(a[edge], 0, 1) * 0.85
    return ndi.gaussian_filter(out, 0.45) * ndi.binary_dilation(keep, iterations=2)


def two_means(px):
    """2-means on Lab samples; returns (labels, centres)."""
    c = np.array([px[np.argmin(px[:, 0])], px[np.argmax(px[:, 0])]])
    for _ in range(12):
        d = ((px[:, None, :] - c[None]) ** 2).sum(-1)
        lab = d.argmin(1)
        for k in range(2):
            if (lab == k).any():
                c[k] = px[lab == k].mean(0)
    return lab, c


def flatten(sid, pick):
    d = os.path.join(ART, f"sym_{sid}")
    im = Image.open(os.path.join(d, pick)).convert("RGBA")
    if im.size != (1024, 1024):
        im = im.resize((1024, 1024), Image.LANCZOS)
    rgba = np.asarray(im).astype(float) / 255
    rgb, a0 = rgba[..., :3], rgba[..., 3]
    alpha = clean_alpha(a0)
    solid = alpha > 0.5
    lab = srgb_to_lab(rgb)
    L = lab[..., 0]
    chroma = np.hypot(lab[..., 1], lab[..., 2])
    ink = solid & (((L < INK_L) & (chroma < INK_C)) | (L < INK_L2))
    ink = ndi.binary_opening(ink, iterations=1) | (solid & (L < INK_L2 - 4))   # no speckle
    # areas: what the ink encloses
    fill = solid & ~ink
    reg, n = ndi.label(fill)
    sizes = ndi.sum(fill, reg, range(1, n + 1)) if n else np.zeros(0)
    small = np.isin(reg, 1 + np.nonzero(sizes < MIN_AREA)[0])
    ink |= small
    reg[small] = 0
    # split areas holding two paints
    out_reg = np.zeros(reg.shape, np.int32)
    nxt = 2
    infos = []
    objs = ndi.find_objects(reg)
    for i, sl in enumerate(objs):
        if sl is None:
            continue
        m = reg[sl] == i + 1
        if not m.any():
            continue
        px = lab[sl][m]
        parts = [(m, px)]
        if len(px) > 400:
            # trim the 2 px next to the ink: anti-aliasing is not a second paint
            core = ndi.binary_erosion(m, iterations=2)
            pc = lab[sl][core] if core.sum() > 200 else px
            kl, cen = two_means(pc)
            if de2000(cen[0][None], cen[1][None])[0] > SPLIT_DE and min((kl == 0).mean(), (kl == 1).mean()) > 0.06:
                dd = ((lab[sl][..., None, :] - cen[None, None]) ** 2).sum(-1).argmin(-1)
                parts = []
                for k in range(2):
                    mk = m & (dd == k)
                    sub, ns = ndi.label(mk)
                    for j in range(1, ns + 1):
                        mj = sub == j
                        if mj.sum() >= MIN_AREA:
                            parts.append((mj, lab[sl][mj]))
        for part in parts:
            mm, pp = part
            med = np.median(pp, 0)
            pi, de = nearest_ink(med)
            col = PAL_RGB[pi] if de <= SNAP_DE else np.clip(np.median(rgb[sl][mm], 0), 0, 1)
            view = out_reg[sl]
            view[mm] = nxt
            ys, xs = np.nonzero(mm)
            infos.append({"id": nxt, "rgb": [round(float(c), 4) for c in col],
                          "ink": PAL_ALL[pi]["name"] if de <= SNAP_DE else None, "dE": round(de, 1),
                          "area": int(mm.sum()),
                          "bbox": [int(sl[1].start + xs.min()), int(sl[0].start + ys.min()),
                                   int(sl[1].start + xs.max() + 1), int(sl[0].start + ys.max() + 1)],
                          "c": [round(float(sl[1].start + xs.mean()), 1), round(float(sl[0].start + ys.mean()), 1)]})
            nxt += 1
    # pixels of a split area left unassigned (tiny bits): give them to the ink
    ink |= fill & (out_reg == 0)
    colours = np.zeros((nxt, 3))
    for r in infos:
        colours[r["id"]] = r["rgb"]
    # every pixel's nearest area (the ink takes its neighbours' colour for the anti-aliased mix)
    has = out_reg > 0
    idx = ndi.distance_transform_edt(~has, return_distances=False, return_indices=True)
    near = out_reg[idx[0], idx[1]]
    flat = colours[near]
    inkc = hex_rgb(INK_HEX)
    # ink amount: 1 on the ink; on the area pixels within 2 px of the ink, by how dark they were
    Lf = srgb_to_lab(flat)[..., 0]
    k = np.clip((Lf - L) / np.maximum(1.0, Lf - 8.0), 0, 1)
    nearink = ndi.binary_dilation(ink, iterations=2) & ~ink
    amt = np.where(ink, 1.0, np.where(nearink, k, 0.0))
    outrgb = flat * (1 - amt[..., None]) + inkc * amt[..., None]
    # the outer edge is ink (no fringe of the old background)
    edge = (alpha > 0.02) & (alpha < 0.98)
    outrgb[edge] = inkc
    labels = out_reg.copy()
    labels[ink & solid] = 1
    labels[~solid] = 0
    o = np.dstack([np.clip(outrgb, 0, 1), np.clip(alpha, 0, 1)])
    Image.fromarray((o * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(d, "base.png"))
    Image.fromarray((np.clip(alpha, 0, 1) * 255 + .5).astype(np.uint8), "L").save(os.path.join(d, "mask.png"))
    Image.fromarray(labels.astype(np.uint16)).save(os.path.join(d, "regions.png"))
    json.dump({"source": pick, "ink": INK_HEX, "areas": infos}, open(os.path.join(d, "regions.json"), "w"), indent=0)
    off = [r for r in infos if r["ink"] is None and r["area"] > 600]
    print(f"{sid}: {len(infos)} areas, ink {int((labels == 1).sum())} px, off-palette big areas: "
          + ", ".join(f"#{r['id']} dE{r['dE']} {r['area']}px" for r in off[:8]))


if __name__ == "__main__":
    flatten(sys.argv[1], sys.argv[2])
