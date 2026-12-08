"""Broadway v3, Gate 6b/6c for the base-game ROOM: the unlit albedo plate (art/bg_base_16x9/).

Source: art/broadway-src/bg4/bar_unlit.png - the picked bar painting (bar_2.png) redrawn by the image model with every
lamp switched off (same layout, checked by bg_layers_bw.py) - at 4K through Real-ESRGAN x4 anime
(art/broadway-src/4k/bg_unlit_v1.png; made here with upscale4k.up4 when missing). The 2026-12-07 repaint call for a
flat unlit room failed (OpenRouter 402, no credit), so this flattener does all of 6b on that painting.

  -> art/bg_base_16x9/base.png      3840x2160 RGB: the UNLIT ALBEDO (flat paint + ink, no shading, glow or reflection)
     art/bg_base_16x9/mask.png      the plate's alpha (opaque everywhere: a full-frame plate)
     art/bg_base_16x9/ink.png       how much of each pixel is line (0..255), for the edge checks
     art/bg_base_16x9/regions.png   16-bit label map (0 = line, 1.. = flat areas)
     art/bg_base_16x9/regions.json  each area: paint, palette name, area, box
     art/bg_base_16x9/flatten.json  the run's numbers (6b/6c checks)

How (the symbol flattener's method, tools/broadway/v3/flatten.py, at room scale - its colour helpers are imported):
  1. LINES: a pixel is line work when it is clearly darker than its own neighbourhood (a black top-hat of Lab L over a
     ~19 px window, relative to that neighbourhood) or near-black AND thin. Big dark surfaces (the ceiling, the amp)
     are not lines: they stay areas (in the symbols every dark pixel is ink; a dark room needs the thin test).
  2. AREAS: everything the lines enclose is ONE flat colour - its median. An area holding two paints of clearly
     different HUE (not just lighter and darker: that is painted shading) is split by flatten.two_means. Specks under
     SPECK px are folded into the area round them (painted highlights and glints vanish by construction).
  3. ALBEDO: the painting is a room at night with the lights off, so every paint is lifted to its true surface value
     (L' = 100 (L/100)^LIFT, chroma kept in proportion) - the shade and light layers darken and light it again.
     Paints within UNIFY_DE of each other become one paint (a painter's limited set: the bricks share a few reds),
     and a paint within flatten.SNAP_DE of a palette ink becomes exactly that ink.
  4. LINE COLOUR: near-black lines are the warm brush ink (rig.json ink); lighter drawn lines (mortar, plank seams,
     folds) are a deep tint of the area they sit in. Each pixel's share of line is how dark it was against its area,
     so the anti-aliasing of the 4K drawing is kept (6c: no jaggies, no halo).
usage: python tools/broadway/v3/bg_flatten.py
"""
import json, os, sys, time
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.dirname(HERE))
import flatten as F          # srgb_to_lab, de2000, nearest_ink, two_means, hex_rgb, PAL_*, INK_HEX, SNAP_DE

ROOT = F.ROOT
SRC = os.path.join(ROOT, "art", "broadway-src")
OUT = os.path.join(ROOT, "art", "bg_base_16x9")
W4, H4 = 3840, 2160
TOPHAT = 19          # px window of the line test (lines at 4K are 3-10 px wide)
REL = 0.30           # a line pixel is darker than its neighbourhood by this share of the neighbourhood's L ...
REL_MIN = 5.0        # ... and by at least this many L
LINE_L = 58.0        # lines are never lighter than this
BLACK_L = 9.0        # near-black ...
THIN = 7             # ... and thinner than 2*THIN px is a line; thicker is a dark surface
SPECK = 160          # px: areas smaller than this fold into their neighbour
LINE_SPECK = 30      # px: line islands smaller than this are dropped (noise, not drawing)
SPLIT_HUE = 18.0     # two clusters inside one area with this much CIEDE2000 at EQUAL lightness are two paints ...
SPLIT_SHARP = 20.0   # ... or this much in all, with a SHARP border between them (few pixels in between: a pattern
SHARP_MID = 0.12     #     like the cowhide or a record in its matte, not a painted gradient)
# the neon signs (1536 px boxes of the painting, as tools/broadway/bg_layers_bw.py SIGNS) and their unlit tube paint
SIGNS = {
    "live_music": ((80, 120, 384, 212), "#bcdcf2"),
    "guitar": ((434, 160, 534, 436), "#f5c4da"),
    "honky_tonk": ((640, 96, 904, 178), "#f4ddb0"),
    "boot": ((1426, 86, 1536, 292), "#f2c0bc"),
    "bar": ((1426, 294, 1536, 372), "#c4ecdf"),
}
TUBE_RING = 3        # px of ink drawn round each tube
LIFT = 0.62          # albedo lift exponent
CHROMA_MAX = 1.7     # chroma grows with the lift, at most this much
UNIFY_DE = 4.5       # paints closer than this become one
INK_CORE_L = 14.0    # a line darker than this (in the painting) is the warm ink; lighter lines take a deep tint


def lab_to_srgb(lab):
    lab = np.asarray(lab, float)
    fy = (lab[..., 0] + 16) / 116
    fx = fy + lab[..., 1] / 500
    fz = fy - lab[..., 2] / 200
    e, k = 216 / 24389, 24389 / 27
    xr = np.where(fx ** 3 > e, fx ** 3, (116 * fx - 16) / k)
    yr = np.where(lab[..., 0] > k * e, fy ** 3, lab[..., 0] / k)
    zr = np.where(fz ** 3 > e, fz ** 3, (116 * fz - 16) / k)
    xyz = np.stack([xr * 0.95047, yr, zr * 1.08883], -1)
    Mi = np.array([[3.2406, -1.5372, -0.4986], [-0.9689, 1.8758, 0.0415], [0.0557, -0.2040, 1.0570]])
    lin = np.clip(xyz @ Mi.T, 0, 1)
    return np.where(lin <= 0.0031308, 12.92 * lin, 1.055 * lin ** (1 / 2.4) - 0.055)


def lift(lab):
    """Night painting -> true surface value: lightness up on a gentle curve, chroma kept in proportion."""
    lab = np.array(lab, float)
    L = np.clip(lab[..., 0], 0.5, 100)
    L2 = 100 * (L / 100) ** LIFT
    k = np.minimum(CHROMA_MAX, (L2 / L) ** 0.55)
    return np.stack([L2, lab[..., 1] * k, lab[..., 2] * k], -1)


def source():
    p4 = os.path.join(SRC, "4k", "bg_unlit_v1.png")
    if not os.path.exists(p4):
        import upscale4k
        im = Image.open(os.path.join(SRC, "bg4", "bar_unlit.png")).convert("RGBA")
        os.makedirs(os.path.dirname(p4), exist_ok=True)
        upscale4k.up4(im, (W4, H4), model="realesrgan-x4plus-anime").convert("RGB").save(p4)
    im = Image.open(p4).convert("RGB")
    if im.size != (W4, H4):
        im = im.resize((W4, H4), Image.LANCZOS)
    return np.asarray(im).astype(np.float32) / 255


def lines_of(L):
    """Line work: darker than its own neighbourhood (relative top-hat), or near-black and thin."""
    Lc = ndi.grey_closing(L, size=(TOPHAT, TOPHAT))
    rel = Lc - L
    line = (rel > np.maximum(REL_MIN, REL * Lc)) & (L < LINE_L)
    black = L < BLACK_L
    thick = ndi.binary_opening(black, structure=np.ones((3, 3), bool), iterations=THIN)
    line |= black & ~thick
    lab, n = ndi.label(line)
    if n:
        sizes = ndi.sum(line, lab, range(1, n + 1))
        line &= np.isin(lab, 1 + np.nonzero(sizes >= LINE_SPECK)[0])
    return line, Lc


def sign_box(name):
    x0, y0, x1, y1 = SIGNS[name][0]
    k = W4 / 1536
    return slice(int(y0 * k), int(y1 * k)), slice(int(x0 * k), int(x1 * k))


def tubes_of(L):
    """Each neon sign's tubes: thin lines brighter than their surroundings in the unlit painting (pale glass) that
    light up in the lit one (art/broadway-src/4k/bg_v1.png, the same drawing with the signs on)."""
    lit = Image.open(os.path.join(SRC, "4k", "bg_v1.png")).convert("RGB")
    out = {}
    for name in SIGNS:
        sl = sign_box(name)
        Lb = L[sl]
        Ll = F.srgb_to_lab(np.asarray(lit.crop((sl[1].start, sl[0].start, sl[1].stop, sl[0].stop))).astype(np.float32) / 255)[..., 0]
        bright = Lb - ndi.grey_opening(Lb, size=(17, 17))
        cand = (bright > 8) & (Lb > 20)
        support = ndi.binary_dilation((Ll - Lb) > 22, iterations=5)
        t = ndi.binary_closing(cand & support, iterations=1)
        lab, n = ndi.label(t)
        if n:
            sizes = ndi.sum(t, lab, range(1, n + 1))
            t = np.isin(lab, 1 + np.nonzero(sizes >= 80)[0])
            # every sign has a tube frame: keep what lies inside the biggest frame (mortar lines lit by the glow are out)
            lab, n = ndi.label(t)
            objs = ndi.find_objects(lab)
            big = max(range(n), key=lambda i: (objs[i][0].stop - objs[i][0].start) * (objs[i][1].stop - objs[i][1].start))
            hull = ndi.binary_dilation(ndi.binary_fill_holes(ndi.binary_closing(lab == big + 1, iterations=4)), iterations=3)
            inside = ndi.sum(hull, lab, range(1, n + 1)) / np.maximum(1, ndi.sum(t, lab, range(1, n + 1)))
            t = np.isin(lab, 1 + np.nonzero(inside > 0.8)[0])
        m = np.zeros(L.shape, bool)
        m[sl] = t
        out[name] = m
        print(f"  neon {name}: {int(t.sum())} px of tube")
    return out


def main():
    t0 = time.time()
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.join(OUT, "masks"), exist_ok=True)
    rgb = source()
    lab = F.srgb_to_lab(rgb).astype(np.float32)
    L = lab[..., 0]
    line, Lc = lines_of(L)
    # ---- the neon signs: their tubes are areas of their own (pale unlit glass), an ink ring round each; the
    #      drawing's tube outlines and the dark shadows the painting gave them are not lines
    tubes = tubes_of(L)
    tube_any = np.zeros(L.shape, bool)
    for m in tubes.values():
        tube_any |= m
    ring = ndi.binary_dilation(tube_any, iterations=TUBE_RING) & ~tube_any
    near_tube = ndi.binary_dilation(tube_any, iterations=TUBE_RING + 10)
    for name in SIGNS:
        sl = sign_box(name)
        line[sl] = ring[sl] | (line[sl] & ~near_tube[sl])
    line &= ~tube_any
    # ---- areas: what the lines enclose
    fill = ~line
    reg, n = ndi.label(fill)
    sizes = ndi.sum(fill, reg, range(1, n + 1)) if n else np.zeros(0)
    small = np.isin(reg, 1 + np.nonzero(sizes < SPECK)[0])
    reg[small] = 0
    print(f"lines {line.mean() * 100:.1f}% of the plate, {n} enclosed areas, {int((sizes < SPECK).sum())} specks folded")
    out_reg = np.zeros(reg.shape, np.int32)
    nxt = 1
    infos = []
    for i, sl in enumerate(ndi.find_objects(reg)):
        if sl is None:
            continue
        m = reg[sl] == i + 1
        if not m.any():
            continue
        parts = [m]
        px = lab[sl][m]
        if len(px) > 1500:
            core = ndi.binary_erosion(m, iterations=3)
            pc = lab[sl][core] if core.sum() > 600 else px
            if len(pc) > 40000:
                pc = pc[np.linspace(0, len(pc) - 1, 40000).astype(int)]
            kl, cen = F.two_means(pc.astype(float))
            c0, c1 = cen[0].copy(), cen[1].copy()
            c1[0] = c0[0]                                  # equal lightness: only a change of paint counts ...
            hue_de = F.de2000(c0[None], c1[None])[0]
            all_de = F.de2000(cen[0][None], cen[1][None])[0]
            dl = cen[1][0] - cen[0][0]
            tt = (pc[:, 0] - cen[0][0]) / (dl if abs(dl) > 1e-3 else 1e-3)
            mid = float(((tt > .3) & (tt < .7)).mean())    # ... or a sharp-edged pattern (few pixels in between)
            if (hue_de > SPLIT_HUE or (all_de > SPLIT_SHARP and mid < SHARP_MID)) and min((kl == 0).mean(), (kl == 1).mean()) > 0.06:
                dd = ((lab[sl][..., None, :] - cen[None, None].astype(np.float32)) ** 2).sum(-1).argmin(-1)
                parts = []
                for k in range(2):
                    sub, ns = ndi.label(m & (dd == k))
                    for j in range(1, ns + 1):
                        mj = sub == j
                        if mj.sum() >= SPECK:
                            parts.append(mj)
        for mm in parts:
            pp = lab[sl][mm]
            if len(pp) > 30000:
                pp = pp[np.linspace(0, len(pp) - 1, 30000).astype(int)]
            med = np.median(pp, 0)
            view = out_reg[sl]
            view[mm] = nxt
            ys, xs = np.nonzero(mm)
            infos.append({"id": nxt, "lab0": [round(float(v), 2) for v in med], "area": int(mm.sum()),
                          "bbox": [int(sl[1].start + xs.min()), int(sl[0].start + ys.min()),
                                   int(sl[1].start + xs.max() + 1), int(sl[0].start + ys.max() + 1)]})
            nxt += 1
    print(f"{len(infos)} flat areas ({time.time() - t0:.0f} s)")
    # ---- albedo: lift, unify into a limited set of paints, snap to the palette
    lab0 = np.array([r["lab0"] for r in infos])
    lab1 = lift(lab0)
    order = np.argsort([-r["area"] for r in infos])
    paints, pidx = [], np.zeros(len(infos), int)
    for i in order:
        if paints:
            d = F.de2000(lab1[i][None], np.array(paints))
            j = int(np.argmin(d))
            if d[j] <= UNIFY_DE:
                pidx[i] = j
                continue
        paints.append(lab1[i].copy())
        pidx[i] = len(paints) - 1
    paints = np.array(paints)
    prgb, pname = [], []
    for p in paints:
        k, de = F.nearest_ink(p)
        if de <= F.SNAP_DE:
            prgb.append(F.PAL_RGB[k]); pname.append(F.PAL_ALL[k]["name"])
        else:
            prgb.append(lab_to_srgb(p)); pname.append(None)
    prgb = np.array(prgb)
    print(f"{len(paints)} paints after unifying ({sum(1 for v in pname if v)} on the palette)")
    colours = np.zeros((nxt, 3), np.float32)
    L0 = np.zeros(nxt, np.float32)
    for r, j in zip(infos, pidx):
        colours[r["id"]] = prgb[j]
        L0[r["id"]] = r["lab0"][0]
        r["paint"] = int(j)
        r["rgb"] = [round(float(c), 4) for c in prgb[j]]
        r["ink"] = pname[j]
    # ---- every pixel's nearest area (lines take their neighbours' colour for the mix)
    has = out_reg > 0
    idx = ndi.distance_transform_edt(~has, return_distances=False, return_indices=True)
    near = out_reg[idx[0], idx[1]]
    del idx
    flat = colours[near]
    Lnear = L0[near]
    # ---- line share: how dark each pixel was against its area (keeps the drawing's anti-aliasing)
    lineish = ndi.binary_dilation(line, iterations=2)
    amt = np.clip((Lnear - L) / np.maximum(4.0, Lnear - 2.0), 0, 1)
    amt = np.where(line, np.maximum(amt, 0.55), np.where(lineish, amt, 0.0))
    amt = np.clip(amt * 1.15, 0, 1)
    # line colour: the warm ink for near-black lines, else a deep tint of its area
    ink = F.hex_rgb(F.INK_HEX).astype(np.float32)
    flat_lab = F.srgb_to_lab(colours[1:]) if nxt > 1 else np.zeros((0, 3))
    tint_lab = np.column_stack([np.minimum(flat_lab[:, 0] * 0.42, 24.0), flat_lab[:, 1] * 0.75, flat_lab[:, 2] * 0.75])
    tints = np.vstack([np.zeros((1, 3)), lab_to_srgb(tint_lab)]).astype(np.float32)
    core_dark = ndi.grey_erosion(L, size=(3, 3)) < INK_CORE_L
    linecol = np.where(core_dark[..., None], ink[None, None], tints[near])
    out = flat * (1 - amt[..., None]) + linecol * amt[..., None]
    # the tubes: pale unlit glass, each sign its own tint, edges anti-aliased into the ink ring
    for name, m in tubes.items():
        sl = sign_box(name)
        ts = ndi.gaussian_filter(m[sl].astype(np.float32), 0.9)
        ts = np.clip(ts * 1.6 - 0.25, 0, 1)
        tint = F.hex_rgb(SIGNS[name][1]).astype(np.float32)
        o = out[sl]
        o[:] = o * (1 - ts[..., None]) + tint * ts[..., None]
        Image.fromarray((m * 255).astype(np.uint8), "L").save(os.path.join(OUT, "masks", f"neon_{name}.png"))
    amt = np.where(tube_any, 0.0, amt)
    out8 = (np.clip(out, 0, 1) * 255 + .5).astype(np.uint8)
    Image.fromarray(out8, "RGB").save(os.path.join(OUT, "base.png"), optimize=False, compress_level=6)
    Image.fromarray(np.full((H4, W4), 255, np.uint8), "L").save(os.path.join(OUT, "mask.png"))
    Image.fromarray((amt * 255 + .5).astype(np.uint8), "L").save(os.path.join(OUT, "ink.png"))
    Image.fromarray(np.where(line, 0, out_reg).astype(np.uint16)).save(os.path.join(OUT, "regions.png"))
    json.dump({"source": "art/broadway-src/4k/bg_unlit_v1.png (bg4/bar_unlit.png x4)", "ink": F.INK_HEX,
               "paints": [{"rgb": [round(float(c), 4) for c in prgb[j]], "ink": pname[j]} for j in range(len(paints))],
               "areas": infos}, open(os.path.join(OUT, "regions.json"), "w"))
    # ---- 6b/6c numbers
    within = 0.0
    for r in infos:
        within += r["area"] * (r["ink"] is not None)
    stats = {"areas": len(infos), "paints": len(paints), "palette_paints": sum(1 for v in pname if v),
             "line_share": round(float(line.mean()), 4), "specks_folded": int((sizes < SPECK).sum()),
             "area_on_palette_share": round(within / max(1, sum(r["area"] for r in infos)), 3),
             "params": {"TOPHAT": TOPHAT, "REL": REL, "REL_MIN": REL_MIN, "LINE_L": LINE_L, "BLACK_L": BLACK_L, "THIN": THIN,
                        "SPECK": SPECK, "SPLIT_HUE": SPLIT_HUE, "LIFT": LIFT, "UNIFY_DE": UNIFY_DE}}
    json.dump(stats, open(os.path.join(OUT, "flatten.json"), "w"), indent=1)
    print(json.dumps(stats))
    print(f"base.png written ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
