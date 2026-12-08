"""Broadway v3 symbol rigs and clips - pure Python (no numpy), read by prep3.py (weights, overlays) and by Blender
(symrig3.py: builds the rig, keys every frame from these functions, renders).

Coordinates: art px on the 1024 base (x right, y down). Blender: 10 units across the base, x right, z up.
A clip function gets the frame f (0-based) and returns a Pose:
    {"base": dict(x, z, r, sx, sz),        # whole symbol, pivot at the bottom of the art (land, hop, squash)
     "mid":  dict(x, z, r, sx, sz),        # whole symbol, pivot at its centre (spin, flip, tilt)
     "b":    {bone: dict(r, x, z, sx, sy)},  # r degrees CCW on screen; x,z units on screen; sx across, sy along the bone
     "ov":   {overlay: alpha},              # unlit overlay layers (neon on, bulbs lit) 0..1
     "lt":   {light: dict(a, s, r)}}        # light sprites (glows, rays): alpha, scale, rotation
Missing entries are the rest pose. fx(clip, rng) returns the particles a clip throws: dicts with kind, f0, f1, front,
and path(t) -> (x, z, scale, rot_deg, alpha) in units, t 0..1.
Clip lengths (frames at 30 fps): CLIPS. Every clip but idle ends on the rest pose; idle loops (frame n == frame 0).
"""
import math

FPS = 30
CLIPS = {"idle": 72, "land": 12, "hit": 46, "appear": 24}
PX = 102.4


def U(px, py):
    return ((px - 512) / PX, (512 - py) / PX)


# ------------------------------------------------------------------ motion helpers

def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def ease_out(x):
    x = clamp(x); return 1 - (1 - x) ** 3


def ease_in(x):
    x = clamp(x); return x ** 3


def ease_io(x):
    x = clamp(x); return x * x * (3 - 2 * x)


def back_out(x, s=1.9):
    x = clamp(x) - 1; return 1 + x * x * ((s + 1) * x + s)


def wave(t, k=1.0, ph=0.0):
    """sin over a loop: t 0..1 (the idle's phase), k whole cycles per loop."""
    return math.sin(2 * math.pi * (k * t + ph))


def spring(f, f0, amp, period=8.0, decay=0.22):
    """A damped kick at frame f0: 0 before it, amp * e^-decay*dt * sin(2pi dt/period) after (starts moving at once)."""
    if f < f0:
        return 0.0
    d = f - f0
    return amp * math.exp(-decay * d) * math.sin(2 * math.pi * d / period)


def ring(f, f0, amp, period=8.0, decay=0.22):
    """A damped release from a displaced pose (cos): amp at f0, oscillating down to 0."""
    if f < f0:
        return amp
    d = f - f0
    return amp * math.exp(-decay * d) * math.cos(2 * math.pi * d / period)


def cr(f, keys):
    """Catmull-Rom through (frame, value) keys: one smooth curve that never stops at a key (an ease per segment
    stops at every key and reads robotic). Flat beyond the ends."""
    if f <= keys[0][0]:
        return keys[0][1]
    if f >= keys[-1][0]:
        return keys[-1][1]
    for i in range(len(keys) - 1):
        f0, v0 = keys[i]
        f1, v1 = keys[i + 1]
        if f0 <= f <= f1:
            fm, vm = keys[i - 1] if i > 0 else (f0 - (f1 - f0), v0)
            fp, vp = keys[i + 2] if i + 2 < len(keys) else (f1 + (f1 - f0), v1)
            t = (f - f0) / (f1 - f0)
            m0 = (v1 - vm) / max(1e-6, f1 - fm) * (f1 - f0)
            m1 = (vp - v0) / max(1e-6, fp - f0) * (f1 - f0)
            t2, t3 = t * t, t * t * t
            return (2 * t3 - 3 * t2 + 1) * v0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * v1 + (t3 - t2) * m1
    return keys[-1][1]


def win(f, a, b):
    """1 inside frames [a, b], eased in and out over 3 frames."""
    return ease_io((f - a + 3) / 3) * ease_io((b + 3 - f) / 3)


# ------------------------------------------------------------------ particle path helpers (units)

def arc(x0, z0, vx, vz, g=-14.0, s0=1.0, s1=1.0, spin=0.0, fade=(0.0, 0.75), dur=1.0):
    """A thrown particle: ballistic from (x0, z0) with velocity (vx, vz) units/s over dur seconds."""
    def p(t):
        tt = t * dur
        a = 1.0 if t < fade[1] else clamp(1 - (t - fade[1]) / max(1e-6, 1 - fade[1]))
        a *= clamp(t / max(1e-6, fade[0])) if fade[0] > 0 else 1.0
        return (x0 + vx * tt, z0 + vz * tt + 0.5 * g * tt * tt, s0 + (s1 - s0) * t, spin * t, a)
    return p


def rise(x0, z0, dx, dz, s0=.6, s1=1.0, sway=0.25, ph=0.0, spin=0.0):
    """A floating particle (a note, steam): drifts up with a sway, grows in, fades out."""
    def p(t):
        a = clamp(t / .15) * clamp((1 - t) / .35)
        return (x0 + dx * ease_out(t) + sway * math.sin(t * 7 + ph), z0 + dz * ease_out(t),
                s0 + (s1 - s0) * ease_out(t), spin * t + 12 * math.sin(t * 9 + ph), a)
    return p


def pop(x, z, s0=0.2, s1=1.0, spin=40.0, hold=.35):
    """A twinkle: pops in at (x, z), turns, holds, shrinks away."""
    def p(t):
        g = back_out(t / .3) if t < .3 else 1.0 if t < .3 + hold else 1 - ease_in((t - .3 - hold) / max(1e-6, .7 - hold))
        return (x, z, max(.01, s0 + (s1 - s0) * g), spin * t, clamp(g * 1.4))
    return p


def P(f, x, z, s=1.0, r=0.0, a=1.0):
    return (x, z, s, r, a)


# ------------------------------------------------------------------ the symbols

SPECS = {}


def spec(sid):
    def deco(cls):
        SPECS[sid] = cls()
        return cls
    return deco


class Spec:
    """Per symbol: bones (name -> head, tail, parent, poly, blur), overlays, lights, and the clips."""
    bones = {}
    overlays = {}          # name -> dict(regions=..., ...) built by prep3.py
    lights = {}            # name -> dict(file, size, at=(px,py), behind=True, tint, bone)
    pieces = {}            # name -> dict(colours/poly/within, bone): cut onto their own layer (prep3.py)
    clips = CLIPS
    tier = "high"

    def idle(self, f, n):
        return {}

    def land(self, f, n):
        return {}

    def hit(self, f, n):
        return {}

    def appear(self, f, n):
        return {}

    def fx(self, clip, rng):
        return []


def squash_land(f, k=1.0, period=7.0):
    """The shared bones of a landing: contact squash, rebound stretch, settle (base pivot)."""
    s = ring(f, 0, .13 * k, period, .32)
    return dict(sx=1 + s * .8, sz=1 - s)


@spec("H1")
class Crooner(Spec):
    """The Crooner: croons and sways; lands with his hat popping and the mic snapping to his mouth; belts a note
    (head back, mic up, notes and rhinestone twinkles); appears in a spotlight with a turn and a 'ta-da'."""
    bones = {
        "head": dict(head=(470, 610), tail=(470, 300), parent=None,
                     poly=[(100, 470), (130, 300), (250, 210), (300, 120), (380, 30), (560, 10), (650, 110), (840, 100),
                           (850, 220), (720, 330), (640, 420), (600, 560), (560, 610), (420, 620), (330, 560),
                           (250, 500)], blur=14),
        "hat": dict(head=(470, 250), tail=(470, 60), parent="head", colours=["#fdf0e2", "#fdf1e3", "#02b9a8"],
                    tol=.05, within=[(90, 0), (920, 0), (920, 512), (90, 512)], grow=6, blur=5),
        "mic": dict(head=(840, 900), tail=(720, 520), parent=None,
                    poly=[(610, 420), (820, 420), (860, 560), (880, 700), (910, 860), (790, 910), (700, 830),
                          (650, 700), (610, 560)], blur=12),
        "point": dict(head=(230, 900), tail=(300, 660), parent=None,
                      poly=[(180, 600), (420, 590), (440, 700), (390, 820), (260, 870), (180, 790)], blur=12),
    }
    MOUTH = U(430, 470)
    MIC = U(714, 440)

    def idle(self, f, n):
        t = f / n
        return {"base": dict(r=wave(t) * 1.2),
                "b": {"head": dict(r=wave(t, 1, -.12) * 3.2, z=wave(t, 2) * .03),
                      "hat": dict(r=wave(t, 1, -.25) * 1.8),
                      "mic": dict(r=wave(t, 1, -.06) * 2.5),
                      "point": dict(r=wave(t, 2, .1) * 3.0, sy=1 + wave(t, 2, .1) * .02)}}

    def land(self, f, n):
        return {"base": squash_land(f),
                "b": {"head": dict(r=spring(f, 1, -5, 9, .25)),
                      "hat": dict(z=max(0, spring(f, 0, .32, 10, .3)), r=spring(f, 1, 7, 10, .25)),
                      "mic": dict(r=spring(f, 0, 9, 9, .28)),
                      "point": dict(r=spring(f, 1, -6, 9, .3))}}

    def hit(self, f, n):
        # anticipation (0-6) -> belt it (6-34, head back, mic up, vibrato) -> the point (26-34) -> settle (34-46)
        up = cr(f, [(0, 0), (5, -.4), (10, 1.0), (32, 1.0), (40, -.15), (46, 0)])
        vib = math.sin(f * 1.9) * 1.6 * win(f, 9, 33)
        thrust = cr(f, [(0, 0), (24, 0), (28, 1.0), (34, .8), (42, 0), (46, 0)])
        return {"base": dict(sx=1 - .04 * up, sz=1 + .08 * up, r=-2.5 * up),
                "b": {"head": dict(r=13 * up + vib, z=.08 * up),
                      "hat": dict(r=-5 * up + spring(f, 10, 7, 10, .2), z=.18 * max(0, up)),
                      "mic": dict(r=14 * up, z=.14 * up),
                      "point": dict(r=-14 * thrust, sy=1 + .18 * thrust, sx=1 + .08 * thrust)}}

    def appear(self, f, n):
        g = back_out(f / 14)
        return {"mid": dict(sx=max(.02, g) * (1 if f > 7 else math.cos(math.pi * (1 - f / 7)) ** 2 * .8 + .2),
                            sz=max(.02, g), r=(1 - ease_out(f / 16)) * -14),
                "b": {"hat": dict(z=.3 * win(f, 12, 18) - 0, r=spring(f, 14, 8, 9, .25)),
                      "point": dict(r=spring(f, 12, -10, 9, .25))}}

    def fx(self, clip, rng):
        out = []
        mx, mz = self.MIC
        if clip == "hit":
            for i in range(6):
                f0 = 8 + i * 5
                out.append(dict(kind=["note", "note2", "note_gold"][i % 3], f0=f0, f1=f0 + 24, front=True,
                                path=rise(mx + rng.uniform(-.2, .3), mz + .5, rng.uniform(1.0, 2.6),
                                          rng.uniform(3.0, 4.2), .9, 1.5, .3, rng.uniform(0, 6))))
            for (px, py), f0 in (((505, 690), 12), ((300, 820), 17), ((700, 790), 22), ((560, 130), 27), ((620, 760), 31)):
                x, z = U(px, py)
                out.append(dict(kind=rng.choice(["twinkle", "twinkle_gold"]), f0=f0, f1=f0 + 12, front=True,
                                path=pop(x, z, .15, 1.0, 70)))
        if clip == "land":
            x, z = U(560, 120)
            out.append(dict(kind="twinkle", f0=2, f1=11, front=True, path=pop(x + .6, z, .15, .8, 60, .2)))
        if clip == "appear":
            for i in range(8):
                a = i / 8 * 2 * math.pi + rng.uniform(-.2, .2)
                out.append(dict(kind=["twinkle", "twinkle_gold", "star"][i % 3], f0=8 + i % 3, f1=23, front=True,
                                path=arc(math.cos(a) * 2, math.sin(a) * 2, math.cos(a) * 7, math.sin(a) * 7 + 2,
                                         -8, .9, .4, rng.uniform(-200, 200), (0, .5), .5)))
        if clip == "idle":
            out.append(dict(kind="note", f0=20, f1=62, front=True, path=rise(mx + .3, mz + .5, 1.6, 3.0, .7, 1.1, .2, 1)))
        return out


# the other symbols (H2..ES) live in rigs_specs.py and register into SPECS
import sys as _sys
if "rigs_specs" in _sys.modules:
    import importlib as _il
    _il.reload(_sys.modules["rigs_specs"])
else:
    import rigs_specs  # noqa: E402,F401
