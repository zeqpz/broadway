"""The fireworks as stills, for where the live loop does not run.

  poster      frontend/assets/bg/xtreme_fireworks.webp: one frame of the loop (1920x1080, black where nothing burns,
              screened over the plate): the reduced-motion rooftop and the Xtreme Bonus's intro card on desktop
  landscape   frontend/assets/mobile/bg_landscape_xtreme.webp: the clean plate with that frame screened in
  portrait    frontend/assets/mobile/bg_portrait_xtreme.webp: the phone's own (taller) painting of the rooftop; its
              three painted cartoon bursts come out the way fw_plate.py takes them out of the desktop plate (each row's
              sky is the lerp of its two clean edges), and three shells simulated by fw_sim.py for that frame go in,
              hidden behind its skyline by a matte of its own
Phones never play the loop (no video, no idle animation on the phone tier): these stills are all they get.
The painted phone plates are kept once in art/fireworks/ (*_painted.png) and every run starts from them.
Run (repo root, after fw_plate.py and fw_sim.py):
  uv run --no-project --with numpy --with scipy --with pillow --with opencv-python-headless python tools/broadway/v3/fireworks/fw_stills.py
"""
import os, shutil, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fw_sim as F                      # noqa: E402

ROOT, ART = F.ROOT, F.ART
ASSETS = os.path.join(ROOT, "frontend", "assets")
POSTER_FRAME = 180                      # t = 6.0 s: a gold chrysanthemum left, a green ring and a small blue peony right
PORTRAIT_TOP = 412                      # (portrait, 1024x1536) the painted bursts lie above this row; the spires'
                                        # red lamps sit just below it ...
PORTRAIT_LOW = 470                      # ... but a few of their falling dots reach this row (clear of the spires)
SPIRES_X = (425, 550)
PORTRAIT_SHOW = [                       # shells for the phone's sky, placed in its own pixels (its skyline is smaller)
    dict(t=0, kind="chrys", at=(230, 250), R=150, c=["gold", "pink"]),
    dict(t=0, kind="ring", at=(805, 215), R=118, c=["green", "gold"]),
    dict(t=0, kind="peony", at=(610, 110), R=92, c=["blue"], gain=.85),
]
PORTRAIT_AGE = [1.05, .85, .9]          # seconds after each break


def keep(src, name):
    p = os.path.join(ART, name)
    if not os.path.exists(p):
        Image.open(src).convert("RGB").save(p)
    return p


def edge_sky(a, left, right):
    L = np.median(a[:, left[0]:left[1]], axis=1)
    R = np.median(a[:, right[0]:right[1]], axis=1)
    x = np.linspace(0, 1, a.shape[1])[None, :, None]
    return L[:, None] * (1 - x) + R[:, None] * x


def save_webp(arr, path, q):
    Image.fromarray(arr).save(path, "WEBP", quality=q, method=6)
    print(f"wrote {os.path.relpath(path, ROOT)} {os.path.getsize(path) / 1e3:.0f} kB")


def main():
    frame = np.asarray(Image.open(os.path.join(F.FRAMES, f"f_{POSTER_FRAME:03d}.png")).convert("RGB"))
    save_webp(frame, os.path.join(ASSETS, "bg", "xtreme_fireworks.webp"), 82)

    # ---- phone, landscape: the desktop plate (clean) at half size with the poster frame screened in
    keep(os.path.join(ASSETS, "mobile", "bg_landscape_xtreme.webp"), "mobile_landscape_painted.png")
    save_webp(F.screen(F.plate_half(), frame), os.path.join(ASSETS, "mobile", "bg_landscape_xtreme.webp"), 86)

    # ---- phone, portrait: its own painting, cleaned, then a still of its own
    src = keep(os.path.join(ASSETS, "mobile", "bg_portrait_xtreme.webp"), "mobile_portrait_painted.png")
    a = np.asarray(Image.open(src).convert("RGB")).astype(np.float32)
    Hp, Wp, _ = a.shape
    sky = edge_sky(a, (4, 50), (980, 1020))
    dev = np.abs(a - sky).sum(-1)
    burst = dev > 12
    burst[PORTRAIT_LOW:] = False
    burst[PORTRAIT_TOP:, SPIRES_X[0]:SPIRES_X[1]] = False
    burst = ndi.binary_dilation(burst, iterations=3)
    burst[PORTRAIT_LOW:] = False
    burst[PORTRAIT_TOP:, SPIRES_X[0]:SPIRES_X[1]] = False
    clean = np.where(burst[..., None], sky, a)
    print(f"portrait: {int(burst.sum())} px of painted bursts taken out")
    # its sky matte: off the gradient by little, joined to the top row (the buildings are navy, far off it)
    model = edge_sky(clean, (4, 50), (980, 1020))
    open_ = np.abs(clean - model).sum(-1) < 16
    lab, _ = ndi.label(open_)
    top = set(np.unique(lab[0])) - {0}
    m = np.isin(lab, list(top))
    m = ndi.binary_closing(m, iterations=2)
    m[:PORTRAIT_TOP - 40] = True
    matte = ndi.gaussian_filter(m.astype(np.float32), .8)[..., None]
    # simulate its shells on fw_sim's canvas (open sky everywhere: the matte above does the hiding)
    one = np.ones((F.SH, F.W, 1), np.float32)
    F.MASKS = dict(sky=one, spill=one, water=np.zeros((F.SH, F.W), np.float32), yy=None)
    T = 30.0
    shells = []
    for i, (spec, age) in enumerate(zip(PORTRAIT_SHOW, PORTRAIT_AGE)):
        sh = F.Shell(100 + i, spec)
        sh.t0 = (T - sh.tr - age) % F.LOOP
        shells.append(sh)
    still = F.render(shells, T % F.LOOP)[:F.SH, :Wp].astype(np.float32) / 255
    fw = np.zeros((Hp, Wp, 3), np.float32)
    fw[:F.SH] = still
    fw *= matte
    out = 1 - (1 - clean / 255) * (1 - fw)
    save_webp((out * 255 + .5).astype(np.uint8), os.path.join(ASSETS, "mobile", "bg_portrait_xtreme.webp"), 86)
    Image.fromarray((m * 255).astype(np.uint8)).save(os.path.join(ART, "portrait_sky.png"))


if __name__ == "__main__":
    main()
