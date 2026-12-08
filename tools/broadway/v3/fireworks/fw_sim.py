"""The Xtreme rooftop's fireworks: aerial shells simulated like real ones, rendered as a seamless 24 s loop of frames.

Each shell is a small physics model, seeded, so every frame is a function of the loop time alone (frames render in any
order, in parallel, and frame 719 runs into frame 0 with no seam):
  lift      the shell leaves its mortar behind the far skyline on a ballistic arc and sheds a faint charcoal tail
  break     at the top of its arc the burst charge throws the stars out over a SPHERE (3D: seen flat, the stars crowd
            the rim, the way a real peony looks), with the shell's own drift added; a short white flash
  flight    each star flies under quadratic air drag plus gravity, dv/dt = -k |v - wind| (v - wind) + g: it snaps
            out, slows to a hang and droops (k is set per shell so the stars reach the shell's radius in ~1.2 s)
  burn      stars light white-hot and settle into their colour, burn for a jittered time and flicker out
  sparks    tailed stars shed charcoal sparks: each spark leaves with a share of its star's velocity, stops fast
            (linear drag), falls, cools from white-gold through orange to dull red and goes out
  types     peony, chrysanthemum, willow, palm, crossette (comets that split in four), strobe, ring, pistil,
            colour change, crackle (each star ends in pops), glitter
  smoke     each break leaves a puff of smoke that drifts on the wind, lit by every burst near it
  light     HDR splat with motion blur (180-degree shutter) -> bloom at four scales (the widest is the haze round a
            burst) -> filmic tone map (hot cores go white, the halo keeps the colour)
  plate     the skyline hides them (art/fireworks/sky.png, from fw_plate.py), the haze glow creeps a little over
            the roofs' edges; the river shows each burst as rippled vertical streaks (water.png)
Writes art/fireworks/frames/f_000..f_719.png: 1920x1080 (the plate's frame at half size), black where nothing burns,
to be SCREENED over the plate (frontend/bgscene.js).

Run (repo root):
  uv run --no-project --with numpy --with pillow --with opencv-python-headless python tools/broadway/v3/fireworks/fw_sim.py
      --preview 3.1,5.0,9.5   render those loop times only, over the plate -> art/fireworks/qa/prev_*.png + sheet
      --frames a:b            render only frames a..b-1 (default: all 720)
"""
import argparse, math, os, sys, time
import numpy as np
import cv2
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
ART = os.path.join(ROOT, "art", "fireworks")
FRAMES = os.path.join(ART, "frames")
QA = os.path.join(ART, "qa")

W, H = 1920, 1080          # the frame: the plate's (3840x2160) at half size
SH = 720                   # the rows that can hold any light: sky + river (sky.png and water.png cover exactly these)
SHORE = 576                # the far shore: the river's reflections mirror about this row
FPS, LOOP = 30, 24.0
NF = int(round(FPS * LOOP))
SHUTTER = 0.5 / FPS        # 180-degree shutter: a star moving 900 px/s draws a 15 px streak
HZ = 240                   # the stars' flight is integrated at this rate
WIND = 7.0                 # px/s to the right: sparks and smoke drift on it
GRAV = 38.0                # px/s^2 on the stars (they fall at sqrt(g/k) ~ 40 px/s once the drag has them)
E_STAR = 24.0              # light of a star at full burn, in splat units (core ~4x white after the tone map)
EXPO = 1.0
GAMMA = 2.1

# star colours as they read on screen (sRGB; taken to linear light below): strontium red, calcium orange, charcoal
# gold, sodium yellow, barium green, copper blue, purple (red + blue), magnesium white
COL = {
    "red": (1.0, .16, .10), "orange": (1.0, .46, .10), "gold": (1.0, .66, .26), "yellow": (1.0, .86, .36),
    "green": (.32, 1.0, .36), "teal": (.22, .95, .86), "blue": (.26, .46, 1.0), "purple": (.72, .32, 1.0),
    "pink": (1.0, .38, .72), "silver": (.88, .92, 1.0), "white": (1.0, 1.0, 1.0),
}


def colour(name):
    c = np.array(COL[name], np.float64) ** 2.2
    luma = c @ np.array([.2126, .7152, .0722])
    return c * (.62 / luma ** .55)         # red and blue read about as bright as gold, white still the hottest


WHITE = colour("white") / colour("white").max()


# ---------------------------------------------------------------- deterministic per-particle randomness
_U = np.uint64
_M = _U(0xFFFFFFFF)


def hsh(*keys):
    """uniform [0, 1) from integer keys, elementwise (broadcasts): the same keys give the same number in any frame"""
    arrs = [np.asarray(k, dtype=np.int64) for k in keys]
    h = np.full(np.broadcast_shapes(*[a.shape for a in arrs]), 0x811C9DC5, dtype=np.uint64)
    for a in arrs:
        h = ((h ^ (a.astype(np.uint64) & _M)) * _U(0x01000193)) & _M
        h ^= h >> _U(16)
        h = (h * _U(0x7FEB352D)) & _M
        h ^= h >> _U(15)
        h = (h * _U(0x846CA68B)) & _M
        h ^= h >> _U(16)
    return h.astype(np.float64) / 4294967296.0


def gauss(h1, h2):
    return np.sqrt(-2 * np.log(np.maximum(h1, 1e-9))) * np.cos(2 * np.pi * h2)


def ember(T):
    """a charcoal spark's colour as it cools: T = 1 fresh (white-gold) .. 0 going out (dull red)"""
    T = np.clip(T, 0, 1)
    return np.stack([np.ones_like(T), .28 + .62 * T ** 1.1, .05 + .40 * T ** 3], -1) ** 2.2


# ---------------------------------------------------------------- the physics
def sphere_dirs(n, rng, jitter=.03):
    i = np.arange(n) + .5
    phi = np.arccos(1 - 2 * i / n)
    th = np.pi * (1 + 5 ** .5) * i
    d = np.stack([np.cos(th) * np.sin(phi), np.sin(th) * np.sin(phi), np.cos(phi)], 1)
    q, _ = np.linalg.qr(rng.standard_normal((3, 3)))
    d = d @ q.T + rng.normal(0, jitter, (n, 3))
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def ring_dirs(n, rng):
    th = np.linspace(0, 2 * np.pi, n, endpoint=False) + rng.uniform(0, 2 * np.pi)
    a, tilt = rng.uniform(0, 2 * np.pi), rng.uniform(.35, 1.05)          # the ring's plane, tipped toward us
    u = np.array([math.cos(a), math.sin(a), 0])
    v = np.array([-math.sin(a) * math.cos(tilt), math.cos(a) * math.cos(tilt), math.sin(tilt)])
    d = np.cos(th)[:, None] * u + np.sin(th)[:, None] * v + rng.normal(0, .02, (n, 3))
    return d / np.linalg.norm(d, axis=1, keepdims=True)


def fly(v0, k, birth, T, p0=None, g=GRAV, wind=WIND):
    """integrate dv/dt = g - k |v - w| (v - w) (semi-implicit: stable at the break's speeds) from each star's birth;
    returns positions and velocities sampled at HZ from t = 0 (a star holds its birth state until it is born)"""
    n = len(v0)
    S = int(T * HZ) + 2
    dt = 1.0 / HZ
    P = np.zeros((S, n, 3), np.float32)
    V = np.zeros((S, n, 3), np.float32)
    p = np.zeros((n, 3)) if p0 is None else np.array(p0, np.float64)
    v = np.array(v0, np.float64)
    kk = np.broadcast_to(np.asarray(k, np.float64), (n,))[:, None]
    bi = np.round(np.broadcast_to(np.asarray(birth, np.float64), (n,)) * HZ).astype(int)
    G = np.array([0., g, 0.])
    Wv = np.array([wind, 0., 0.])
    for s in range(S):
        P[s] = p
        V[s] = v
        act = (s >= bi)[:, None]
        sp = np.linalg.norm(v - Wv, axis=1)[:, None]
        vn = (v + dt * (G + kk * sp * Wv)) / (1 + kk * sp * dt)
        v = np.where(act, vn, v)
        p = np.where(act, p + v * dt, p)
    return P, V


def sample(A, idx, t):
    """A (S, n, 3) sampled at times t for stars idx (broadcasting), linear between the HZ steps"""
    f = np.clip(t * HZ, 0, A.shape[0] - 1.001)
    i = f.astype(np.int64)
    w = (f - i)[..., None].astype(np.float32)
    return A[i, idx] * (1 - w) + A[i + 1, idx] * w


# ---------------------------------------------------------------- shells
def stars(rng, dirs, R, snap, life, jit, c1, I0, c2=None, chg=None, vscale=1.0, kscale=1.0, extra=None,
          tail=None, strobe=None, pop=None, birth=None, p0=None, mix=None, steady=False):
    """one group of stars thrown from the break; R = the radius they reach in ~1.2 s, snap = how hard they start
    (k v0: higher snaps out faster and hangs longer)"""
    n = len(dirs)
    k = math.log(1 + snap * 1.2) / R
    v0 = snap / k
    speed = v0 * vscale * (1 + rng.normal(0, .045, n))
    v = dirs * speed[:, None]
    if extra is not None:
        v = v + extra
    kk = k * kscale * (1 + rng.normal(0, .06, n))
    birth = np.zeros(n) if birth is None else np.asarray(birth, np.float64)
    death = birth + life * np.clip(1 + rng.normal(0, jit, n), .55, 1.5)
    P, V = fly(v, kk, birth, death.max() + .05, p0)
    col1 = np.broadcast_to(colour(c1), (n, 3)).copy()
    if mix:                                                  # a two-colour shell: every other star
        col1[rng.random(n) < .5] = colour(mix)
    col2 = col1 if c2 is None else np.broadcast_to(colour(c2), (n, 3)).copy()
    tchg = np.full(n, np.inf) if chg is None else birth + (death - birth) * (chg + rng.normal(0, .04, n))
    return dict(P=P, V=V, birth=birth, death=death, c1=col1, c2=col2, tchg=tchg,
                I0=np.full(n, float(I0)) * (1 + rng.normal(0, .12, n)).clip(.6, 1.4),
                tail=tail, strobe=strobe, pop=pop, n=n, steady=steady, toff=0.0)


def TAIL(rate, life, drag, grav, gain, kind="char", carry=.16, jit=14.0):
    return dict(rate=rate, life=life, b=drag, g=grav, gain=gain, kind=kind, carry=carry, jit=jit)


class Shell:
    def __init__(self, sid, spec):
        rng = np.random.default_rng(7919 * sid + 17)
        self.sid, self.kind = sid, spec["kind"]
        self.t0 = spec["t"] % LOOP
        self.bx, self.by = spec["at"]
        self.R = R = spec["R"]
        self.gain = spec.get("gain", 1.0)
        cs = spec.get("c", ["gold"])
        c1, c2 = cs[0], cs[1] if len(cs) > 1 else None
        k = self.kind
        n = lambda base: max(8, int(round(base * (R / 150) ** .75)))   # (smaller, farther shells: fewer stars)

        # ---- the lift: a ballistic arc from the mortar behind the skyline to the break at its top
        ly = spec.get("ly", 600.0)
        Hh = ly - self.by
        self.tr = tr = spec.get("rise", 1.25 + Hh / 400)
        lx = self.bx + spec.get("lean", rng.uniform(-30, 30))
        gl = 2 * Hh / tr ** 2
        lv = np.array([[(self.bx - lx) / tr, -gl * tr, 0.0]])
        P, V = fly(lv, 0.0, 0.0, tr, p0=[[lx - self.bx, Hh, 0.0]], g=gl, wind=0.0)
        bright_lift = k == "palm"
        lift = dict(P=P, V=V, birth=np.zeros(1), death=np.array([tr]), c1=colour("gold")[None], c2=colour("gold")[None],
                    tchg=np.full(1, np.inf), I0=np.array([.55 if bright_lift else .22]), n=1, steady=True, toff=0.0,
                    tail=TAIL(260 if bright_lift else 120, .75 if bright_lift else .42, 3.2 if bright_lift else 4.5, 40,
                              .15 if bright_lift else .06, carry=.06, jit=10), strobe=None, pop=None)
        drift = np.array([(self.bx - lx) / tr * .5, rng.normal(0, 6), 0.0])      # the shell's own motion at the break
        G = []
        if k == "peony":
            G.append(stars(rng, sphere_dirs(n(135), rng), R, 30, 1.55, .09, c1, 1.0, mix=c2, extra=drift))
        elif k == "chrys":
            G.append(stars(rng, sphere_dirs(n(115), rng), R, 30, 1.7, .08, c1, .9, c2=c2, chg=.72 if c2 else None, extra=drift,
                           tail=TAIL(42, .62, 3.0, 30, .10)))
        elif k == "willow":
            G.append(stars(rng, sphere_dirs(n(62), rng), R, 20, 3.7, .10, c1, .30, extra=drift,
                           tail=TAIL(120, 2.0, 1.1, 22, .055, carry=.10, jit=8)))
        elif k == "palm":
            G.append(stars(rng, sphere_dirs(spec.get("arms", 9), rng, jitter=.08), R, 24, 2.05, .06, c1, 1.5,
                           kscale=.55, extra=drift, tail=TAIL(250, 1.7, 1.6, 30, .10, carry=.12)))
        elif k == "crossette":
            m = n(12)
            par = stars(rng, sphere_dirs(m, rng, jitter=.06), R, 26, .62, .10, c1, 1.25, extra=drift,
                        tail=TAIL(150, .5, 3.4, 30, .10), pop=dict(K=1, spread=0.0, win=0.0, gain=5.0))
            G.append(par)
            bpos, bvel, bt = [], [], []
            for i in range(m):
                td = par["death"][i]
                p = sample(par["P"], i, np.array(td))
                v = sample(par["V"], i, np.array(td))
                e1 = np.cross(v, rng.standard_normal(3))
                e1 /= np.linalg.norm(e1)
                e2 = np.cross(v / np.linalg.norm(v), e1)
                for d in (e1, -e1, e2, -e2):
                    bpos.append(p)
                    bvel.append(v * .25 + d * rng.uniform(300, 360))
                    bt.append(td)
            ch = stars(rng, np.zeros((len(bt), 3)), R, 26, .95, .14, c2 or c1, 1.05, birth=np.array(bt),
                       p0=np.array(bpos), extra=np.array(bvel), kscale=1.5, tail=TAIL(110, .45, 3.6, 30, .09))
            G.append(ch)
        elif k == "strobe":
            G.append(stars(rng, sphere_dirs(n(72), rng), R, 24, 2.9, .07, c1, 1.25, extra=drift,
                           strobe=dict(hz=11.0, duty=.42)))
        elif k == "ring":
            G.append(stars(rng, ring_dirs(n(56), rng), R, 30, 1.6, .07, c1, 1.15, extra=drift))
            if c2:
                G.append(stars(rng, sphere_dirs(14, rng), R, 30, 1.3, .1, c2, 1.0, vscale=.28, extra=drift))
        elif k == "pistil":
            G.append(stars(rng, sphere_dirs(n(115), rng), R, 30, 1.65, .08, c1, .95, extra=drift,
                           tail=TAIL(34, .5, 3.2, 30, .08)))
            G.append(stars(rng, sphere_dirs(n(46), rng), R, 30, 1.35, .1, c2 or "white", 1.15, vscale=.42, extra=drift))
        elif k == "change":
            G.append(stars(rng, sphere_dirs(n(125), rng), R, 30, 1.95, .08, c1, 1.0, c2=c2, chg=.52, extra=drift))
        elif k == "crackle":
            G.append(stars(rng, sphere_dirs(n(80), rng), R, 28, .95, .13, c1, .85, extra=drift,
                           tail=TAIL(50, .35, 4.0, 30, .08), pop=dict(K=4, spread=11.0, win=.5, gain=2.4)))
        elif k == "glitter":
            G.append(stars(rng, sphere_dirs(n(85), rng), R, 26, 2.15, .08, c1, .65, extra=drift,
                           tail=TAIL(70, .85, 2.4, 26, .11, kind="glitter")))
        else:
            raise ValueError(k)
        for g in G:
            g["toff"] = tr
        self.groups = [lift] + G
        for g in self.groups:
            end = g["death"].max()
            if g["tail"]:
                end += g["tail"]["life"] * 1.45
            if g["pop"]:
                end += g["pop"]["win"] + .1
            g["end"] = end
        self.until = max(g["toff"] + g["end"] for g in self.groups) + .1
        # the light it gives (mean star colour) and its smoke
        cols = np.concatenate([g["c1"] for g in G])
        self.hue = cols.mean(0) / max(cols.mean(0).max(), 1e-6)
        self.smoke = spec.get("smoke", 1.0) * (1.5 if k == "willow" else 1.0)
        self.tex = sid % 6

    def light(self, a):
        """the light the burst throws on the smoke around it at break-age a (rgb, rough)"""
        if a < 0:
            return np.zeros(3)
        tot = 7.0 * math.exp(-a / .06)                 # the break's flash
        for g in self.groups[1:]:
            alive = (a >= g["birth"]) & (a < g["death"])
            tot += (g["I0"][alive]).sum() * .018
            if g["tail"]:
                tot += alive.sum() * g["tail"]["gain"] * g["tail"]["rate"] * g["tail"]["life"] * .004
        return tot * self.gain * self.hue


# ---------------------------------------------------------------- the show: 24 s, left and right of the board
# (at = the break, in frame px. At 16:9 the window shows x 71..1849, y 40..1040 of the frame (16:10 and 5:4 crop the
#  sides more); the board's frame hides x ~ 560..1360 below y ~ 68 and the logo sign x 1382..1704, y 184..429, so
#  the right-hand shells break above the sign or beside it)
SHOW = [
    dict(t=0.00, kind="peony", at=(300, 205), R=150, c=["red", "white"]),
    dict(t=0.85, kind="chrys", at=(1660, 130), R=165, c=["gold", "pink"]),
    dict(t=2.05, kind="willow", at=(205, 150), R=175, c=["gold"]),
    dict(t=3.05, kind="ring", at=(1520, 95), R=115, c=["green", "gold"]),
    dict(t=3.55, kind="peony", at=(1770, 245), R=85, c=["blue"], gain=.8),
    dict(t=4.55, kind="crossette", at=(420, 105), R=155, c=["gold", "gold"]),
    dict(t=5.75, kind="palm", at=(1690, 120), R=165, c=["gold"], arms=9),
    dict(t=6.60, kind="strobe", at=(255, 225), R=140, c=["silver"]),
    dict(t=7.80, kind="change", at=(340, 135), R=150, c=["green", "red"]),
    dict(t=7.80, kind="change", at=(1620, 120), R=150, c=["green", "red"], lean=-20),
    dict(t=9.35, kind="crackle", at=(1760, 190), R=130, c=["gold"]),
    dict(t=10.20, kind="peony", at=(175, 260), R=95, c=["purple"], gain=.85),
    dict(t=10.80, kind="chrys", at=(430, 160), R=170, c=["gold", "red"]),
    dict(t=12.00, kind="willow", at=(1625, 95), R=185, c=["gold"]),
    dict(t=13.30, kind="pistil", at=(300, 110), R=170, c=["blue", "gold"]),
    dict(t=14.30, kind="strobe", at=(1740, 200), R=125, c=["green"]),
    dict(t=15.00, kind="palm", at=(165, 175), R=150, c=["gold"], arms=8),
    dict(t=16.10, kind="peony", at=(1500, 110), R=140, c=["pink", "teal"]),
    dict(t=16.45, kind="peony", at=(1775, 150), R=90, c=["blue"], gain=.8),
    dict(t=17.40, kind="ring", at=(345, 205), R=115, c=["orange", "silver"]),
    dict(t=18.05, kind="glitter", at=(235, 110), R=165, c=["silver"]),
    dict(t=18.60, kind="crossette", at=(1680, 125), R=160, c=["red", "gold"]),
    dict(t=19.80, kind="willow", at=(285, 140), R=180, c=["gold"]),
    dict(t=20.60, kind="change", at=(1610, 135), R=145, c=["blue", "gold"]),
    dict(t=21.60, kind="crackle", at=(420, 230), R=125, c=["gold"]),
    dict(t=22.60, kind="chrys", at=(1775, 110), R=165, c=["silver", "blue"]),
    dict(t=23.30, kind="peony", at=(150, 120), R=100, c=["green"], gain=.85),
]


# ---------------------------------------------------------------- rendering
class Acc:
    """points to splat this frame: x, y (frame px) and rgb energy"""
    def __init__(self):
        self.x, self.y, self.c = [], [], []

    def add(self, x, y, c):
        if np.size(x):
            self.x.append(np.ravel(x).astype(np.float32))
            self.y.append(np.ravel(y).astype(np.float32))
            self.c.append(np.reshape(c, (-1, 3)).astype(np.float32))

    def splat(self):
        img = np.zeros((SH * W, 3), np.float32)
        if not self.x:
            return img.reshape(SH, W, 3)
        x = np.concatenate(self.x) - .5
        y = np.concatenate(self.y) - .5
        c = np.concatenate(self.c)
        ix, iy = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
        fx, fy = x - ix, y - iy
        idx, wts, cc = [], [], []
        for dx, dy, w in ((0, 0, (1 - fx) * (1 - fy)), (1, 0, fx * (1 - fy)), (0, 1, (1 - fx) * fy), (1, 1, fx * fy)):
            X, Y = ix + dx, iy + dy
            ok = (X >= 0) & (X < W) & (Y >= 0) & (Y < SH)
            idx.append(Y[ok] * W + X[ok])
            wts.append(w[ok])
            cc.append(c[ok])
        idx = np.concatenate(idx)
        wts = np.concatenate(wts)
        cc = np.concatenate(cc)
        for ch in range(3):
            img[:, ch] = np.bincount(idx, weights=wts * cc[:, ch], minlength=SH * W)
        return img.reshape(SH, W, 3)


def env(sh, gi, g, A):
    """a star's burn at age A: lights in 0.05 s, dims a little, flickers and goes out over its last fifth"""
    b, d = g["birth"], g["death"]
    u = (A - b) / (d - b)
    on = (A >= b) & (A < d)
    ramp = np.clip((A - b) / .05, 0, 1)
    if g["steady"]:
        return on * ramp * (.85 + .15 * hsh(sh.sid, gi, np.arange(g["n"]), np.floor(A * 30)))
    fade = np.clip((1 - u) / .2, 0, 1) ** .8
    flick = np.where(u > .72, .35 + .65 * hsh(sh.sid, gi, np.arange(g["n"]), np.floor(A * 24)), 1.0)
    return on * ramp * (1 - .28 * np.clip(u, 0, 1)) * fade * flick


def draw_stars(acc, sh, gi, g, a):
    ns = 6
    A = (a - SHUTTER * np.linspace(0, 1, ns))[:, None] * np.ones((1, g["n"]))     # (ns, n): the shutter's sub-times
    idx = np.arange(g["n"])[None, :]
    e = env(sh, gi, g, A)
    if g["strobe"]:
        s = g["strobe"]
        ph = hsh(sh.sid, gi, idx[0], 99)
        flash = hsh(sh.sid, gi, idx[0], np.floor((a - g["birth"]) * s["hz"] + ph)) < s["duty"]
        e = e * np.where((a - g["birth"]) > .35, flash * 1.9, 1.0)[None, :]
    live = e > 1e-4
    if not live.any():
        return
    pos = sample(g["P"], idx, np.maximum(A, g["birth"][None, :]))
    w = np.clip((A - g["birth"]) / .09, 0, 1)[..., None]               # white-hot as they light
    k = np.clip((A - g["tchg"]) / .1, 0, 1)[..., None]                  # colour change (a short cross-fade)
    col = (g["c1"][None] * (1 - k) + g["c2"][None] * k)
    col = col * w + WHITE * 1.6 * (1 - w)
    rgb = col * (e * g["I0"][None] * E_STAR * sh.gain / ns)[..., None]
    acc.add((sh.bx + pos[..., 0])[live], (sh.by + pos[..., 1])[live], rgb[live])


def draw_sparks(acc, sh, gi, g, a):
    tl = g["tail"]
    r, L = tl["rate"], tl["life"]
    top = min(a, g["death"].max())
    j0 = max(0, int(math.floor((a - 1.45 * L - g["birth"].max() * 0) * r)))
    j0 = max(j0, int(math.floor(g["birth"].min() * r)))
    j1 = int(math.floor(top * r)) + 1
    if j1 <= j0:
        return
    NN, JJ = np.meshgrid(np.arange(g["n"]), np.arange(j0, j1), indexing="ij")
    key = (sh.sid, gi, NN, JJ)
    te = (JJ + hsh(*key, 1)) / r
    Ls = L * (.55 + .9 * hsh(*key, 2))
    tau = a - te
    ok = (te >= g["birth"][NN]) & (te < g["death"][NN]) & (tau >= 0) & (tau < Ls)
    if not ok.any():
        return
    NN, JJ, te, Ls, tau = NN[ok], JJ[ok], te[ok], Ls[ok], tau[ok]
    key = (sh.sid, gi, NN, JJ)
    ps = sample(g["P"], NN, te)
    vs = sample(g["V"], NN, te)
    u0x = vs[:, 0] * tl["carry"] + gauss(hsh(*key, 3), hsh(*key, 4)) * tl["jit"] - WIND
    u0y = vs[:, 1] * tl["carry"] + gauss(hsh(*key, 5), hsh(*key, 6)) * tl["jit"]
    b, gs = tl["b"], tl["g"]
    u = tau / Ls
    T = 1 - u
    I = tl["gain"] * E_STAR * sh.gain * T ** 1.6
    if tl["kind"] == "glitter":                       # glitter: each spark flashes now and then as it falls
        I = I * np.where(hsh(*key, np.floor(tau * 18)) > .72, 3.2, .35)
        col = ember(T) * .55 + WHITE * .45
    else:
        col = ember(T)
    for tt in (tau, np.maximum(tau - SHUTTER, 0)):
        e = np.exp(-b * tt)
        s1 = (1 - e) / b
        x = sh.bx + ps[:, 0] + WIND * tt + u0x * s1
        y = sh.by + ps[:, 1] + u0y * s1 + gs / b * (tt - s1)
        acc.add(x, y, col * (I * .5)[:, None])


def draw_pops(acc, sh, gi, g, a):
    p = g["pop"]
    n = g["n"]
    N, K = np.meshgrid(np.arange(n), np.arange(p["K"]), indexing="ij")
    tp = g["death"][N] + (.04 + p["win"] * hsh(sh.sid, gi, N, K, 7) if p["win"] > 0 else 0.0)
    vis = (tp > a - 1.0 / FPS) & (tp <= a)
    if not vis.any():
        return
    N, K, tp = N[vis], K[vis], tp[vis]
    pd = sample(g["P"], N, np.maximum(g["death"][N] - .01, 0))
    off = np.stack([gauss(hsh(sh.sid, gi, N, K, 8), hsh(sh.sid, gi, N, K, 9)),
                    gauss(hsh(sh.sid, gi, N, K, 10), hsh(sh.sid, gi, N, K, 11))], -1) * p["spread"]
    x = sh.bx + pd[:, 0] + off[:, 0]
    y = sh.by + pd[:, 1] + off[:, 1] + 10 * (tp - g["death"][N])
    col = np.array([1.0, .86, .62]) * p["gain"] * E_STAR * sh.gain
    acc.add(x, y, np.broadcast_to(col, (len(x), 3)))


# ---------------------------------------------------------------- smoke
def _smoke_textures(count=6, n=160):
    rng = np.random.default_rng(4242)
    yy, xx = np.mgrid[0:n, 0:n]
    r = np.hypot(xx - n / 2 + .5, yy - n / 2 + .5) / (n / 2)
    out = []
    for _ in range(count):
        f = np.zeros((n, n), np.float32)
        for o in range(4):                                   # billows: big lumps, finer curls on them
            b = cv2.GaussianBlur(rng.standard_normal((n, n)).astype(np.float32), (0, 0), n / 7 / 2 ** o)
            f += b / (b.std() + 1e-6) * .5 ** o
        f = (f - f.mean()) / (f.std() + 1e-6)
        d = np.exp(-(r / .55) ** 2 * 1.6) * np.clip(.6 + .4 * f, 0, None)
        d *= np.clip((1 - r) * 4, 0, 1)
        out.append((d / d.max()).astype(np.float32))
    return out


SMOKE_TEX = None


def smoke_layer(shells, t, sw, shh):
    """smoke at a quarter of the frame's size: each break's puff, drifting, lit by the bursts near it"""
    global SMOKE_TEX
    if SMOKE_TEX is None:
        SMOKE_TEX = _smoke_textures()
    out = np.zeros((shh, sw, 3), np.float32)
    sc = sw / W
    lights = []
    for sh in shells:
        a = (t - sh.t0) % LOOP - sh.tr
        if 0 <= a < sh.until:
            lights.append((sh.bx + WIND * .8 * a, sh.by, sh.R, sh.light(a)))
    for sh in shells:
        a = (t - sh.t0) % LOOP - sh.tr
        if not 0 <= a < 13:
            continue
        cx, cy = sh.bx + WIND * .9 * a, sh.by - 1.5 * a
        rad = sh.R * (.32 + .72 * (1 - math.exp(-a / .9)) + .03 * a)
        rho = sh.smoke * min(1, a / .25) * math.exp(-a / 5.0) * (1 - max(0, a - 11) / 2)
        lit = np.array([.010, .009, .014])                     # the city's glow on it
        for lx, ly, lR, L in lights:
            lit = lit + L * math.exp(-((lx - cx) ** 2 + (ly - cy) ** 2) / (2 * (1.3 * lR) ** 2))
        tex = SMOKE_TEX[sh.tex]
        size = max(4, int(2 * rad * sc))
        img = cv2.resize(tex if sh.sid % 2 else tex[:, ::-1], (size, size), interpolation=cv2.INTER_AREA)
        x0, y0 = int(round(cx * sc - size / 2)), int(round(cy * sc - size / 2))
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(sw, x0 + size), min(shh, y0 + size)
        if xb <= xa or yb <= ya:
            continue
        patch = img[ya - y0:yb - y0, xa - x0:xb - x0, None] * (rho * .032) * lit[None, None, :].astype(np.float32)
        out[ya:yb, xa:xb] += patch
    return out


# ---------------------------------------------------------------- the frame
MASKS = None


def masks():
    global MASKS
    if MASKS is None:
        sky = np.asarray(Image.open(os.path.join(ART, "sky.png")).convert("L"), np.float32) / 255
        water = np.asarray(Image.open(os.path.join(ART, "water.png")).convert("L"), np.float32) / 255
        assert sky.shape == (SH, W) and water.shape == (SH, W), (sky.shape, water.shape)
        halo = cv2.GaussianBlur(sky, (0, 0), 22)
        spill = np.maximum(sky, .45 * halo)                    # the haze glow creeps over the roofs' edges
        spill[SHORE:] = sky[SHORE:]
        yy = np.arange(SH, dtype=np.float32)[:, None] * np.ones((1, W), np.float32)
        MASKS = dict(sky=sky[..., None], spill=spill[..., None], water=water, yy=yy)
    return MASKS


def reflect(src, t, m):
    """the river: each burst as rippled vertical streaks below it (mirrored about the shore, squeezed 4x)"""
    y0, y1 = SHORE, 704
    half = cv2.resize(src[:SHORE], (W // 2, SHORE // 2), interpolation=cv2.INTER_AREA)
    yw = np.arange(y0, y1, dtype=np.float32)[:, None]
    xw = np.arange(W, dtype=np.float32)[None, :]
    d = (yw - y0) / (y1 - y0)                                  # 0 at the far shore .. 1 at the roof wall
    ph = 2 * np.pi * t / LOOP
    dx = (3 + 9 * d) * (np.sin(xw * .021 + yw * .9 + ph * 9) * .6 + np.sin(xw * .0071 - yw * .43 + ph * 5) * .4)
    sy = SHORE - (yw - y0) * 4.0 + (4 + 10 * d) * np.sin(yw * 1.3 + xw * .004 + ph * 7)
    mx = ((xw + dx) / 2).astype(np.float32)
    my = (np.clip(sy, 0, SHORE - 1) / 2).astype(np.float32) * np.ones((1, W), np.float32)
    r = cv2.remap(half, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)
    r = cv2.GaussianBlur(r, (0, 0), sigmaX=1.2, sigmaY=5)
    glint = .3 + .7 * np.clip(np.sin(yw * 1.7 + 2.2 * np.sin(xw * .013 + ph * 6) + ph * 11), 0, 1) ** 2
    return r * (glint * .26 * m["water"][y0:y1])[..., None]


def tonemap(lin):
    """filmic, hue-kept: the brightest channel rolls off (1 - e^-x) and the others keep their share of it, so a halo
    stays red; only the hottest cores bleach toward white, the way a film or a sensor clips them"""
    m = lin.max(-1, keepdims=True) * EXPO + 1e-6
    mt = 1 - np.exp(-m)
    c = lin * EXPO * (mt / m)
    wh = np.clip((m - 1.6) / 7.0, 0, 1) ** .75 * .85
    c = c + (mt - c) * wh
    return np.clip((c - .002) / .998, 0, 1) ** (1 / GAMMA)


def render(shells, t):
    m = masks()
    acc = Acc()
    haze = []                                                   # (x, y, sigma, rgb): break flashes lighting the haze
    for sh in shells:
        al = (t - sh.t0) % LOOP
        if al > sh.until:
            continue
        for gi, g in enumerate(sh.groups):
            ag = al - g["toff"]
            if ag < 0 or ag > g["end"]:
                continue
            draw_stars(acc, sh, gi, g, ag)
            if g["tail"]:
                draw_sparks(acc, sh, gi, g, ag)
            if g["pop"]:
                draw_pops(acc, sh, gi, g, ag)
        a = al - sh.tr
        if 0 <= a < .25:
            f = math.exp(-a / .045) * sh.gain
            acc.add(np.array([sh.bx]), np.array([sh.by]), (WHITE * np.array([1, .95, .85]) * 40 * E_STAR * f)[None])
            haze.append((sh.bx, sh.by, sh.R * .9, (sh.hue * .5 + .5) * 6500 * f))
    S = acc.splat()
    core = cv2.GaussianBlur(S, (0, 0), .75)
    b1 = cv2.GaussianBlur(S, (0, 0), 2.6)
    q2 = cv2.resize(S, (W // 2, SH // 2), interpolation=cv2.INTER_AREA)
    b2 = cv2.GaussianBlur(q2, (0, 0), 5)                       # ~10 px
    q4 = cv2.resize(q2, (W // 4, SH // 4), interpolation=cv2.INTER_AREA)
    b3 = cv2.GaussianBlur(q4, (0, 0), 8)                       # ~32 px
    q8 = cv2.resize(q4, (W // 8, SH // 8), interpolation=cv2.INTER_AREA)
    b4 = cv2.GaussianBlur(q8, (0, 0), 12)                      # ~96 px: the haze round a burst
    if haze:                                                    # the break's flash on the haze (an extra wide glow)
        yy, xx = np.mgrid[0:SH // 8, 0:W // 8].astype(np.float32)
        for x, y, s, rgb in haze:
            g = np.exp(-((xx - x / 8) ** 2 + (yy - y / 8) ** 2) / (2 * (s / 8) ** 2)) / (2 * np.pi * (s / 8) ** 2 * 64)
            b4 += g[..., None] * rgb[None, None, :].astype(np.float32)
    smoke = smoke_layer(shells, t, W // 4, SH // 4)
    up = lambda im: cv2.resize(im, (W, SH), interpolation=cv2.INTER_LINEAR)
    near = core + .55 * b1 + .45 * up(b2) + up(.40 * b3 + smoke)
    far = up(1.25 * b4)
    lin = near * m["sky"] + far * m["spill"]
    lin[SHORE:704] += reflect(near + far, t, m)
    out = tonemap(lin)
    frame = np.zeros((H, W, 3), np.uint8)
    frame[:SH] = (out * 255 + .5).astype(np.uint8)
    return frame


# ---------------------------------------------------------------- driver
_SHELLS = None


def shells():
    global _SHELLS
    if _SHELLS is None:
        _SHELLS = [Shell(i, s) for i, s in enumerate(SHOW)]
    return _SHELLS


def _job(i):
    f = render(shells(), i / FPS)
    cv2.imwrite(os.path.join(FRAMES, f"f_{i:03d}.png"), f[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1])
    return i


def plate_half():
    p = os.path.join(ART, "plate_clean.png")
    return np.asarray(Image.open(p).convert("RGB").resize((W, H), Image.LANCZOS), np.float32) / 255


def screen(plate, frame):
    f = frame.astype(np.float32) / 255
    return ((1 - (1 - plate) * (1 - f)) * 255 + .5).astype(np.uint8)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview")
    ap.add_argument("--frames")
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 4) - 4))
    args = ap.parse_args()
    t0 = time.time()
    sh = shells()
    print(f"{len(sh)} shells built in {time.time() - t0:.1f}s; until max {max(s.until for s in sh):.1f}s", flush=True)
    if args.preview:
        os.makedirs(QA, exist_ok=True)
        plate = plate_half()
        tiles = []
        for ts in args.preview.split(","):
            t = float(ts)
            t1 = time.time()
            f = render(sh, t)
            print(f"t={t:.2f}  {time.time() - t1:.2f}s  max={f.max()}", flush=True)
            Image.fromarray(f).save(os.path.join(QA, f"raw_{t:05.2f}.png"))
            c = screen(plate, f)
            Image.fromarray(c).save(os.path.join(QA, f"prev_{t:05.2f}.png"))
            tiles.append(Image.fromarray(c[:SH]).resize((960, 360), Image.LANCZOS))
        cols = 2
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (960 * cols, 360 * rows))
        for i, tl in enumerate(tiles):
            sheet.paste(tl, ((i % cols) * 960, (i // cols) * 360))
        sheet.save(os.path.join(QA, "sheet.png"))
        return
    os.makedirs(FRAMES, exist_ok=True)
    a, b = (0, NF)
    if args.frames:
        a, b = (int(v) for v in args.frames.split(":"))
    from multiprocessing import Pool
    with Pool(args.jobs) as pool:
        done = 0
        for _ in pool.imap_unordered(_job, range(a, b), chunksize=4):
            done += 1
            if done % 60 == 0:
                print(f"{done}/{b - a} frames  {time.time() - t0:.0f}s", flush=True)
    print(f"done {b - a} frames in {time.time() - t0:.0f}s -> {FRAMES}")


if __name__ == "__main__":
    main()
