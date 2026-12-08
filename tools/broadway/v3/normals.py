"""Broadway v3, Gate 6d input: a normal map (and its height) for a flat symbol, so the ONE lighting rig can shade it.

  art/sym_<ID>/base.png + regions.png -> art/sym_<ID>/normal.png (tangent space, OpenGL: +x right, +y up, RGB)
                                         art/sym_<ID>/depth.png (16-bit height)

The flat art is "inflated" the way a 2D lighting artist does it: the whole silhouette rises into one dome (the big
form, which is what the cel shadow should follow), and every inked area adds a small pillow of its own (sub-forms: the
hat brim, a cheek, a pickle). Separate pieces named in PIECES (hand-picked areas, e.g. a raised arm) get their own
dome so they read as in front. Numbers in art/lighting/rig.json "normals".

usage: python tools/broadway/v3/normals.py <ID|all>
"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ART = os.path.join(ROOT, "art")
RIG = json.load(open(os.path.join(ART, "lighting", "rig.json"), encoding="utf-8"))["normals"]
IDS = ["H1", "H2", "H3", "H4", "H5", "H6", "H7", "L1", "L3", "L4", "M", "BS", "ES"]


def poisson(mask, res):
    """Smooth inflation (Lumo-style): solve -lap(h) = 1 inside the mask, h = 0 outside, at `res` px, then sqrt (a round
    cross-section). No medial-axis crease, unlike a distance transform. Returns h at the mask's size, in px."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.linalg import spsolve
    H, W = mask.shape
    f = res / max(H, W)
    small = np.asarray(Image.fromarray((mask * 255).astype(np.uint8)).resize((round(W * f), round(H * f)), Image.BILINEAR)) > 127
    small = ndi.binary_erosion(small, iterations=1) if small.sum() > 400 else small
    idx = -np.ones(small.shape, np.int64)
    ys, xs = np.nonzero(small)
    n = len(ys)
    if n == 0:
        return np.zeros(mask.shape)
    idx[ys, xs] = np.arange(n)
    rows, cols, vals = [np.arange(n)], [np.arange(n)], [np.full(n, 4.0)]
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        yy, xx = ys + dy, xs + dx
        ok = (yy >= 0) & (yy < small.shape[0]) & (xx >= 0) & (xx < small.shape[1])
        j = np.full(n, -1)
        j[ok] = idx[yy[ok], xx[ok]]
        m = j >= 0
        rows.append(np.arange(n)[m]); cols.append(j[m]); vals.append(np.full(m.sum(), -1.0))
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(n, n)).tocsr()
    h = np.zeros(small.shape)
    h[ys, xs] = spsolve(A, np.ones(n))
    h = np.sqrt(np.maximum(h, 0)) / f                       # px at full size
    big = np.asarray(Image.fromarray(h.astype(np.float32)).resize((W, H), Image.BICUBIC))
    return np.maximum(big, 0) * mask


def rim_mask(solid, length=96):
    """Where the teal rim (from behind-right, rig.json rim.dir) can reach: march from every pixel toward the rim
    light; once it has left the art, any art met again within `length` px blocks it (the mic in front of the
    jaw, an arm across the chest). 1 = open to the rim light."""
    rd = np.array(json.load(open(os.path.join(ART, "lighting", "rig.json"), encoding="utf-8"))["rim"]["dir"])
    dx, dy = rd[0], -rd[2]                         # screen: x right, rows down (Blender z up)
    nrm = np.hypot(dx, dy)
    dx, dy = dx / nrm, dy / nrm
    H, W = solid.shape
    gap = np.zeros_like(solid)
    occ = np.zeros_like(solid)
    for k in range(1, length + 1):
        sx, sy = int(round(dx * k)), int(round(dy * k))
        sh = np.zeros_like(solid)                 # sh[y, x] = solid[y + sy, x + sx]
        ys0, ys1 = max(0, -sy), min(H, H - sy)
        xs0, xs1 = max(0, -sx), min(W, W - sx)
        sh[ys0:ys1, xs0:xs1] = solid[ys0 + sy:ys1 + sy, xs0 + sx:xs1 + sx]
        occ |= gap & sh
        gap |= ~sh
    m = ndi.gaussian_filter((~occ).astype(float), 3)
    return np.clip(m, 0, 1)


def make(sid):
    d = os.path.join(ART, f"sym_{sid}")
    base = np.asarray(Image.open(os.path.join(d, "base.png")).convert("RGBA")).astype(float) / 255
    reg = np.asarray(Image.open(os.path.join(d, "regions.png"))).astype(np.int32)
    a = base[..., 3]
    solid = a > 0.5
    p = RIG["dome_power"]
    # the big form: the silhouette's dome, kept gentle in the middle and steep at the edge (power < 1)
    h = RIG["silhouette_dome"] * poisson(solid, 256) * 1.1
    # sub-forms: a pillow per inked area, scaled by the area's own size so small bits do not spike
    areas = reg >= 2
    lab = np.where(areas, reg, 0)
    sub = poisson(areas, 512)                             # every inked area its own pillow, in one solve
    h += RIG["region_dome"] * np.minimum(sub, 60)
    # the ink lines sit in the surface (take their neighbours' height: no trenches along every line)
    ink = reg == 1
    if ink.any():
        idx = ndi.distance_transform_edt(ink, return_distances=False, return_indices=True)
        h = np.where(ink, h[idx[0], idx[1]], h)
    h = ndi.gaussian_filter(h, RIG["blur_px_at_1024"] * base.shape[0] / 1024)
    h *= solid
    gy, gx = np.gradient(h)                      # gy: down the rows
    k = RIG["strength"]
    n = np.dstack([-gx * k, gy * k, np.ones_like(h)])   # +x right, +y UP (rows go down, so +gy flips)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    rgb = (n * 0.5 + 0.5)
    rgb[~solid] = (0.5, 0.5, 1.0)
    Image.fromarray((rgb * 255 + .5).astype(np.uint8), "RGB").save(os.path.join(d, "normal.png"))
    rm = rim_mask(solid)
    Image.fromarray((rm * 255 + .5).astype(np.uint8), "L").save(os.path.join(d, "rimmask.png"))
    hh = (h / max(1e-6, h.max()) * 65535).astype(np.uint16)
    Image.fromarray(hh).save(os.path.join(d, "depth.png"))
    print(sid, "normal ok, max height", round(float(h.max()), 1))


if __name__ == "__main__":
    for s in (IDS if sys.argv[1] == "all" else sys.argv[1].split(",")):
        make(s)
