"""Broadway v3: everything a symbol's Blender rig needs that is easier done outside Blender.

  art/sym_<ID>/w_<bone>.png   256 px weight maps (exclusive: a bone's own area minus its children's), w_root.png
  art/sym_<ID>/ov_<name>.png  unlit overlay layers (rigs.py Spec.overlays: lit neon, lit bulbs, ...)
  art/blender/parts3/<ID>/parts.json   {"size": [1000, 1000]} for the packer (10 units = the base's 1024 px)

usage: python tools/broadway/v3/prep3.py <ID,ID..|all>
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rigs

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
ART = os.path.join(ROOT, "art")
WS = 256


def poly_mask(poly, blur):
    """a polygon, or a list of polygons (their union)"""
    im = Image.new("L", (1024, 1024), 0)
    polys = poly if isinstance(poly[0][0], (list, tuple)) else [poly]
    for pl in polys:
        ImageDraw.Draw(im).polygon([tuple(p) for p in pl], fill=255)
    m = np.asarray(im).astype(float) / 255
    return ndi.gaussian_filter(m, blur) if blur else m


def load_art(sid):
    d = os.path.join(ART, f"sym_{sid}")
    base = np.asarray(Image.open(os.path.join(d, "base.png")).convert("RGBA")).astype(float) / 255
    reg = np.asarray(Image.open(os.path.join(d, "regions.png"))).astype(np.int32)
    info = {a["id"]: a for a in json.load(open(os.path.join(d, "regions.json")))["areas"]}
    return base, reg, info


def hexrgb(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255


def colour_mask(art, colours, tol=.12, within=None, grow=6, fill=True, min_area=0):
    """The flat areas near one of `colours` (inside `within`), grown over their ink outline, holes filled."""
    base, reg, info = art
    want = [hexrgb(h) for h in colours]
    ids = [i for i, a in info.items() if min(np.abs(np.array(a["rgb"]) - w).sum() for w in want) < tol]
    m = np.isin(reg, ids)
    if within:
        m &= poly_mask(within, 0) > .5
    if min_area:
        lab, n = ndi.label(m)
        sizes = ndi.sum(m, lab, range(1, n + 1))
        m = np.isin(lab, 1 + np.nonzero(sizes >= min_area)[0])
    if grow:
        m = ndi.binary_closing(m, iterations=grow)
        m = ndi.binary_dilation(m, iterations=grow)
    if fill:
        m = ndi.binary_fill_holes(m)
    if within:
        m &= poly_mask(within, 0) > .5
    return m


def part_mask(art, v):
    """A bone's (or piece's) area: a polygon, or flat colour areas (colours=..., within=poly), minus `minus`."""
    if not v.get("colours") and not v.get("poly"):
        return np.zeros((1024, 1024))                 # a pivot only (its piece rides it; no art bends with it)
    if v.get("colours"):
        m = colour_mask(art, v["colours"], v.get("tol", .12), v.get("within") or v.get("poly"), v.get("grow", 6),
                        v.get("fill", True), v.get("min_area", 0)).astype(float)
    else:
        m = poly_mask(v["poly"], 0)
    if v.get("ink"):
        # take the ink that hangs off the area too (a flame's thin black tips): any dark pixel within `ink` px of it
        base = art[0]
        dark = (base[..., 3] > .1) & (base[..., :3].mean(-1) < .3)
        near = ndi.binary_dilation(m > .5, iterations=v["ink"])
        add = ndi.binary_dilation(near & dark, iterations=4)
        if v.get("within"):
            add &= poly_mask(v["within"], 0) > .5
        m = np.maximum(m, add.astype(float))
    if v.get("minus"):
        mm = v["minus"]
        m = m * (1 - colour_mask(art, mm["colours"], mm.get("tol", .12), mm.get("within"), mm.get("grow", 4)))
    return m


def weights(sid, sp, art):
    d = os.path.join(ART, f"sym_{sid}")
    raw = {b: part_mask(art, v) for b, v in sp.bones.items()}
    # a parent's area always covers its children's (the hat is part of the head)
    def depth(b):
        p = sp.bones[b].get("parent")
        return 0 if not p else 1 + depth(p)
    for b in sorted(sp.bones, key=depth, reverse=True):
        p = sp.bones[b].get("parent")
        if p:
            raw[p] = np.maximum(raw[p], raw[b])
    masks = {b: ndi.gaussian_filter(raw[b], sp.bones[b].get("blur", 10)) if sp.bones[b].get("blur", 10) else raw[b]
             for b in sp.bones}
    excl = {}
    for b, v in sp.bones.items():
        m = masks[b].copy()
        for c, cv in sp.bones.items():
            if cv.get("parent") == b:
                m = m - masks[c]
        excl[b] = np.clip(m, 0, 1)
    tops = [b for b, v in sp.bones.items() if not v.get("parent")]
    cover = np.clip(sum((masks[b] for b in tops), np.zeros((1024, 1024))), 0, None)
    over = np.maximum(cover, 1.0)                     # where top-level areas overlap, share
    for b in excl:
        excl[b] = excl[b] / over
    root = np.clip(1 - cover, 0, 1)
    for name, m in list(excl.items()) + [("root", root)]:
        im = Image.fromarray((np.clip(m, 0, 1) * 255 + .5).astype(np.uint8), "L").resize((WS, WS), Image.BILINEAR)
        im.save(os.path.join(d, f"w_{name}.png"))
    for f in os.listdir(d):
        if f.startswith("w_") and f[2:-4] not in excl and f != "w_root.png":
            os.remove(os.path.join(d, f))


def radial_piece(base, c, n, src_deg, r_in, r_out, keep=None, extend=None):
    """A spinning part with n-fold symmetry (a spur rowel) whose art is partly hidden: rebuilt from one clean sector
    (centred on src_deg, counter-clockwise from +x, screen y down) copied round the centre; the hub (r < r_in) is
    taken as drawn. Returns (piece RGBA, the hole to fill in the base: the disc minus `keep` polygons)."""
    H, W = base.shape[:2]
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    dx, dy = xx - c[0], c[1] - yy
    r = np.hypot(dx, dy)
    th = np.degrees(np.arctan2(dy, dx))
    step = 360.0 / n
    ths = src_deg + ((th - src_deg + step / 2) % step) - step / 2
    sx = c[0] + r * np.cos(np.radians(ths))
    sy = c[1] - r * np.sin(np.radians(ths))
    out = np.zeros_like(base)
    for ch in range(4):
        out[..., ch] = ndi.map_coordinates(base[..., ch], [sy, sx], order=1, mode="constant")
    hub = r < r_in
    out[hub] = base[hub]
    disc = r < r_out
    out[~disc] = 0
    hole = disc.copy()
    if keep:
        hole &= poly_mask(keep, 0) < .5
    return out, hole, extend


def clear_hole(rig, hole, extend):
    """a radial piece's disc is left empty (the points spin over nothing), with the part it was fixed to carried on
    under its hub by repeating that part's own column (extend = (x_from, x_to, y0, y1))"""
    rig[hole] = 0
    if extend:
        x_from, x_to, y0, y1 = extend
        col = rig[y0:y1, x_from].copy()
        for x in range(min(x_to, x_from), max(x_to, x_from)):
            rig[y0:y1, x] = col
    return rig


def pieces(sid, sp, art):
    """Parts that turn far or slide over the art (a spinning rowel, a sawing bow) get their own layer:
    piece_<name>.png = the part cut out; base_rig.png = the base with every piece taken out and the hole filled
    from the nearest art round it (the flat colours carry on under it; pieces rarely move far off their spot)."""
    d = os.path.join(ART, f"sym_{sid}")
    base, reg, info = art
    for f in os.listdir(d):
        if f.startswith("piece_") or f == "base_rig.png":
            os.remove(os.path.join(d, f))
    if not getattr(sp, "pieces", None):
        return
    hole = np.zeros((1024, 1024), bool)
    clear = np.zeros((1024, 1024), bool)
    radial_holes = []
    for name, v in sp.pieces.items():
        if v.get("radial"):
            out, m, ext = radial_piece(base, **v["radial"])
            radial_holes.append((m, ext))
            Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8), "RGBA").save(
                os.path.join(d, f"piece_{name}.png"))
            print(f"  {sid} piece {name}: radial, {int(m.sum())} px cleared")
            continue
        m = part_mask(art, v) > .5
        out = base.copy()
        out[..., 3] *= m
        Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(d, f"piece_{name}.png"))
        hole |= ndi.binary_dilation(m, iterations=1)
        if v.get("clear"):                  # it floats on nothing (a flame): leave the hole see-through, not filled
            clear |= ndi.binary_dilation(m, iterations=1)
        print(f"  {sid} piece {name}: {int(m.sum())} px")
    # fill: nearest pixel outside the hole (colour and alpha), so flat areas carry on under the piece
    idx = ndi.distance_transform_edt(hole, return_distances=False, return_indices=True)
    filled = base[idx[0], idx[1]]
    # ink that only outlined the piece is not carried into the hole as a smear: nearest non-ink instead
    ink = (reg == 1) & ~hole
    idx2 = ndi.distance_transform_edt(hole | ink, return_distances=False, return_indices=True)
    filled2 = base[idx2[0], idx2[1]]
    near_ink = ink[idx[0], idx[1]]
    filled = np.where(near_ink[..., None], filled2, filled)
    rig = np.where(hole[..., None], filled, base)
    rig[clear, 3] = 0
    for m, ext in radial_holes:
        rig = clear_hole(rig, m, ext)
    Image.fromarray((np.clip(rig, 0, 1) * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(d, "base_rig.png"))


def overlays(sid, sp):
    """Overlay recipes: {"name": dict(colours=[hex..], within=poly|None, paint=hex|None, glow=(hex, blur, gain))}:
    the base's areas whose flat colour is near one of `colours` (inside `within`) are cut out; `paint` repaints
    them (a lit bulb, a lit tube); `glow` adds a soft halo of that colour round them (a light layer)."""
    if not sp.overlays:
        return
    d = os.path.join(ART, f"sym_{sid}")
    base, reg, info = load_art(sid)
    for name, o in sp.overlays.items():
        want = [np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255 for h in o["colours"]]
        ids = [i for i, a in info.items() if min(np.abs(np.array(a["rgb"]) - w).sum() for w in want) < o.get("tol", .18)]
        m = np.isin(reg, ids)
        if o.get("within"):
            m &= poly_mask(o["within"], 0) > .5
        if o.get("min_area"):
            lab, n = ndi.label(m)
            sizes = ndi.sum(m, lab, range(1, n + 1))
            m = np.isin(lab, 1 + np.nonzero(sizes >= o["min_area"])[0])
        if o.get("group"):                       # keep every k-th blob by angle round a centre (bulb chase groups)
            cx, cy, k, j = o["group"]
            lab, n = ndi.label(m)
            keep = np.zeros_like(m)
            cs = ndi.center_of_mass(m, lab, range(1, n + 1))
            order = sorted(range(n), key=lambda i: np.arctan2(cs[i][0] - cy, cs[i][1] - cx))
            for rank, i in enumerate(order):
                if rank % k == j:
                    keep |= lab == i + 1
            m = keep
        m = ndi.binary_dilation(m, iterations=o.get("grow", 1))
        out = np.zeros((1024, 1024, 4))
        if o.get("paint"):
            col = np.array([int(o["paint"][i:i + 2], 16) for i in (1, 3, 5)]) / 255
            # keep a little of the art's own light/dark inside (a white core line stays white)
            lum = base[..., :3].mean(-1, keepdims=True)
            out[..., :3] = np.clip(col * (.75 + .5 * lum), 0, 1)
            out[..., 3] = m * base[..., 3]
        if o.get("glow"):
            gh, gb, gain = o["glow"]
            gcol = np.array([int(gh[i:i + 2], 16) for i in (1, 3, 5)]) / 255
            g = np.clip(ndi.gaussian_filter(m.astype(float), gb) * gain, 0, 1)
            a0 = out[..., 3]
            a = a0 + g * (1 - a0)
            out[..., :3] = np.where(a[..., None] > 0, (out[..., :3] * a0[..., None] + gcol * (g * (1 - a0))[..., None])
                                    / np.maximum(a, 1e-6)[..., None], 0)
            out[..., 3] = a
        Image.fromarray((np.clip(out, 0, 1) * 255 + .5).astype(np.uint8), "RGBA").save(os.path.join(d, f"ov_{name}.png"))
        print(f"  {sid} overlay {name}: {int(m.sum())} px from {len(ids)} areas")


def main(ids):
    for sid in ids:
        sp = rigs.SPECS[sid]
        art = load_art(sid)
        weights(sid, sp, art)
        pieces(sid, sp, art)
        overlays(sid, sp)
        pd = os.path.join(ART, "blender", "parts3", sid)
        os.makedirs(pd, exist_ok=True)
        json.dump({"size": [1000, 1000]}, open(os.path.join(pd, "parts.json"), "w"))
        print(sid, "prep ok:", ", ".join(sp.bones) or "(no bones)")


if __name__ == "__main__":
    main(list(rigs.SPECS) if sys.argv[1] == "all" else sys.argv[1].split(","))
