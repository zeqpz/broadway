"""Broadway v3 symbol specs H2..ES (H1 is in rigs.py). Each symbol moves like itself: what it is decides how it lands,
how it wins and how it appears; the particles are its own (confetti from the bride, crumbs and sauce from the chicken,
hay from the bull, sparks off a horseshoe). Coordinates: 1024 art px (x right, y down); poses in units, degrees CCW.
"""
import math

from rigs import (FPS, CLIPS, U, Spec, spec, clamp, ease_out, ease_in, ease_io, back_out, wave, spring, ring, cr,
                  win, arc, rise, pop, squash_land)


# ------------------------------------------------------------------ shared bits

def circ(cx, cy, r, n=28):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def decay(f, f0, k=.25):
    """1 at f0, falling off after; 0 before."""
    return 0.0 if f < f0 else math.exp(-(f - f0) * k)


def pulses(f, starts, k=.3):
    return min(1.0, sum(decay(f, s, k) for s in starts))


def flick(f, ph, k=1.0):
    """a flame's flicker (three incommensurate sines; for clips that do not loop)."""
    return (math.sin(f * .9 * k + ph) + .6 * math.sin(f * 1.7 * k + ph * 2.1) + .35 * math.sin(f * 3.1 * k + ph * .7)) / 1.95


def lflick(t, ph):
    """a looping flicker for idles (whole cycles per loop)."""
    return (wave(t, 7, ph) + .6 * wave(t, 11, ph * 1.7) + .35 * wave(t, 17, ph * .4)) / 1.95


def burst(rng, kinds, n, x, z, f0, f1, speed=(4.0, 7.0), up=2.0, s=(.8, .5), g=-12.0, spread=(0.0, 2 * math.pi),
          r0=0.0):
    out = []
    for i in range(n):
        a = rng.uniform(*spread)
        v = rng.uniform(*speed)
        a0 = f0 + rng.randint(0, 2)
        out.append(dict(kind=kinds[i % len(kinds)], f0=a0, f1=f1, front=True,
                        path=arc(x + math.cos(a) * r0, z + math.sin(a) * r0, math.cos(a) * v, math.sin(a) * v + up, g,
                                 s[0], s[1], rng.uniform(-420, 420), (0, .55), (f1 - a0) / FPS)))
    return out


def puffp(x, z, dx, dz, s0=.7, s1=1.8, spin=25.0):
    def p(t):
        return (x + dx * ease_out(t), z + dz * ease_out(t), s0 + (s1 - s0) * ease_out(t), spin * t,
                clamp(t / .08) * clamp(1 - t) ** 1.3)
    return p


def puffs(x, z, f0, n=2, side=1.0, kind="puff", s=(.7, 1.8), f1=None):
    out = []
    for i in range(n):
        sd = side if n == 1 else (-1 if i % 2 == 0 else 1) * abs(side)
        out.append(dict(kind=kind, f0=f0, f1=f1 or f0 + 14, front=True,
                        path=puffp(x, z, sd * (1.0 + .4 * i), .35 + .25 * i, s[0], s[1], 30 * sd)))
    return out


def glide(x0, z0, x1, z1, s=3.0, rot=-40.0, a=.85):
    """a light streak sweeping across (a shine on metal)."""
    def p(t):
        e = ease_io(t)
        return (x0 + (x1 - x0) * e, z0 + (z1 - z0) * e, s, rot, a * math.sin(math.pi * clamp(t)))
    return p


def chase(f, speed, n=3, lo=.12):
    k = (f // speed) % n
    return {f"b{j}": (1.0 if j == k else lo) for j in range(n)}


# ------------------------------------------------------------------ H2 the Bachelorette

@spec("H2")
class Bachelorette(Spec):
    """Woo! Bobs to the beat waving her glow stick; lands with the veil flicking; wins with a crouch, a jump and three
    fist pumps under a shower of confetti; appears popping up from below, stick thrust high."""
    bones = {
        "head": dict(head=(440, 640), tail=(440, 330),
                     poly=[(130, 560), (130, 330), (170, 190), (330, 90), (450, 30), (560, 40), (700, 110), (730, 200),
                           (700, 330), (660, 470), (610, 560), (560, 615), (460, 625), (360, 605), (270, 560)], blur=18),
        "hat": dict(head=(450, 330), tail=(450, 60), parent="head", colours=["#fc2f8a", "#fd308b", "#de195d"],
                    tol=.06, within=[(130, 20), (770, 20), (770, 300), (720, 440), (130, 440)], grow=6, blur=5),
        "veil": dict(head=(190, 400), tail=(120, 680), parent="head", colours=["#fdeedc"], tol=.05,
                     within=[(40, 370), (250, 370), (250, 720), (40, 720)], grow=6, blur=8),
        "hair": dict(head=(260, 520), tail=(170, 950), colours=["#fdc011"], tol=.05,
                     within=[(40, 470), (320, 470), (320, 1024), (40, 1024)], grow=4, blur=14),
        "arm": dict(head=(660, 800), tail=(850, 300),
                    poly=[(590, 830), (600, 700), (660, 580), (730, 450), (790, 330), (840, 280), (900, 300),
                          (880, 360), (820, 440), (770, 560), (720, 700), (700, 840)], blur=14),
        "fist": dict(head=(850, 300), tail=(820, 70), parent="arm",
                     poly=[(770, 30), (880, 20), (930, 170), (970, 230), (975, 370), (900, 385), (820, 340), (790, 250),
                           (780, 150)], blur=8),
    }
    lights = {"stick": dict(file="glow_pink", size=3.6, at=(860, 190), bone="fist")}
    STICK = U(820, 80)

    def idle(self, f, n):
        t = f / n
        beat = wave(t, 4)
        return {"base": dict(sz=1 + .012 * max(0, beat), sx=1 - .006 * max(0, beat)),
                "b": {"head": dict(r=3 * wave(t, 2, .05) + 1.2 * beat),
                      "hat": dict(r=1.5 * wave(t, 2, -.1)),
                      "veil": dict(r=4 * wave(t, 2, -.2)),
                      "hair": dict(r=1.6 * wave(t, 2, -.15)),
                      "arm": dict(r=4 * wave(t, 2, -.05)),
                      "fist": dict(r=10 * wave(t, 2, -.18))},
                "lt": {"stick": dict(a=.55 + .25 * wave(t, 4), s=1 + .08 * wave(t, 4))}}

    def land(self, f, n):
        return {"base": squash_land(f),
                "b": {"head": dict(r=spring(f, 1, -4, 10, .25)),
                      "hat": dict(z=max(0, spring(f, 0, .25, 11, .3)), r=spring(f, 1, 6, 10, .25)),
                      "veil": dict(r=spring(f, 1, 12, 12, .2)),
                      "hair": dict(r=spring(f, 1, -4, 12, .22)),
                      "arm": dict(r=spring(f, 0, -9, 10, .25)),
                      "fist": dict(r=spring(f, 1, 16, 10, .22))},
                "lt": {"stick": dict(a=.45 + .55 * decay(f, 0, .2), s=1.25)}}

    def hit(self, f, n):
        crouch = cr(f, [(0, 0), (5, 1), (8, -.3), (12, 0)])
        hop = cr(f, [(0, 0), (6, 0), (11, 1), (16, 0), (46, 0)])
        thud = -ring(f, 16, .12, 7, .3) if f >= 16 else 0.0
        beats = (20, 28, 36)
        pump = sum(spring(f, b, 1, 8, .3) for b in beats)
        back = cr(f, [(0, 0), (8, 0), (12, 1), (30, 1), (42, 0), (46, 0)])
        return {"base": dict(z=.55 * hop, sz=1 - .1 * crouch + .08 * hop + thud, sx=1 + .06 * crouch - .04 * hop - .6 * thud),
                "b": {"head": dict(r=7 * back + 2 * pump),
                      "hat": dict(z=.22 * max(0, hop) + max(0, spring(f, 16, .2, 10, .3)), r=spring(f, 12, 8, 10, .2)),
                      "veil": dict(r=-10 * hop + spring(f, 16, 14, 12, .2)),
                      "hair": dict(r=-3 * hop + spring(f, 16, 5, 12, .2)),
                      "arm": dict(r=-12 * crouch + 6 * hop - 10 * pump),
                      "fist": dict(r=-14 * crouch + sum(spring(f, b + 1, 20, 8, .28) for b in beats))},
                "lt": {"stick": dict(a=.6 + .4 * pulses(f, (11,) + beats), s=1.1 + .5 * pulses(f, beats, .35))}}

    def appear(self, f, n):
        g = back_out(f / 12)
        return {"base": dict(z=-3.5 * (1 - ease_out(f / 10)), sx=.85 + .15 * clamp(g, 0, 1.2), sz=max(.05, g)),
                "b": {"arm": dict(r=-12 * (1 - back_out(clamp((f - 6) / 10)))),
                      "fist": dict(r=spring(f, 14, 16, 9, .25)),
                      "veil": dict(r=spring(f, 8, 10, 11, .2)),
                      "hat": dict(z=max(0, spring(f, 10, .25, 11, .3)))},
                "lt": {"stick": dict(a=clamp((f - 12) / 3) * (.6 + .4 * decay(f, 14, .2)), s=1.3)}}

    def fx(self, clip, rng):
        sx, sz = self.STICK
        conf = ["confetti_pink", "confetti_gold", "confetti_blue", "star_pink"]
        if clip == "hit":
            out = burst(rng, conf, 16, -.4, 3.2, 10, 44, (3.5, 7.5), 4.0, (1.0, .8), -11.0, (math.pi * .1, math.pi * .9))
            for b in (20, 28, 36):
                out.append(dict(kind="star_pink", f0=b, f1=b + 11, front=True, path=pop(sx + .5, sz + .3, .2, 1.1, 80)))
            return out
        if clip == "land":
            return [dict(kind="twinkle", f0=1, f1=10, front=True, path=pop(sx + .4, sz + .2, .2, .9, 70, .15))]
        if clip == "appear":
            return burst(rng, conf, 9, sx, sz, 12, 24, (3, 6), 3.0, (.9, .7), -10.0)
        if clip == "idle":
            return [dict(kind="star_pink", f0=30, f1=42, front=True, path=pop(sx + .3, sz + .4, .15, .8, 80))]
        return []


# ------------------------------------------------------------------ H3 the Fiddler

BOW_D = (0.538, 0.843)                      # the bow's axis on screen (units, toward the tip, z up)


def bow(k):
    return dict(x=BOW_D[0] * k, z=BOW_D[1] * k)


@spec("H3")
class Fiddler(Spec):
    """Eyes shut in bliss, sawing slow; lands with his hat hopping; wins with a breakneck hoedown (the bow flies,
    notes pour off the strings, a string snaps and curls at the end); appears with a sweep of the bow and a hat tip."""
    bones = {
        "head": dict(head=(400, 720), tail=(400, 300), colours=["#f6e6d7", "#fdad77", "#da9548", "#fab65f", "#9c4a30"],
                     tol=.06, within=[(40, 0), (770, 0), (770, 470), (620, 470), (620, 740), (330, 750), (180, 620),
                                      (140, 480), (40, 480)], grow=6, blur=12),
        "hat": dict(head=(380, 300), tail=(380, 60), parent="head", colours=["#da9548", "#fab65f", "#9c4a30"], tol=.06,
                    within=[(40, 0), (770, 0), (770, 470), (40, 470)], grow=6, blur=6),
        "fiddle": dict(head=(520, 640), tail=(950, 480),
                       poly=[(440, 450), (1000, 420), (1015, 600), (900, 700), (600, 725), (450, 700)], blur=14),
        "bow": dict(head=(440, 880), tail=(745, 390),
                    poly=[(300, 780), (400, 745), (500, 765), (535, 830), (505, 905), (450, 1010), (345, 1015),
                          (295, 945)], blur=16),
    }
    pieces = {"bow": dict(colours=["#a94d27", "#f4e7c9"], tol=.05, within=[(350, 976), (378, 994), (777, 368), (749, 350)],
                          grow=5, fill=False, bone="bow")}
    HOLE = U(600, 600)
    STRINGS = U(610, 545)

    def idle(self, f, n):
        t = f / n
        return {"b": {"head": dict(r=3 * wave(t, 1, .1) + 1.0 * wave(t, 4)),
                      "hat": dict(r=1.5 * wave(t, 1, -.05)),
                      "fiddle": dict(r=1.5 * wave(t, 1)),
                      "bow": bow(.18 * wave(t, 2))}}

    def land(self, f, n):
        return {"base": squash_land(f),
                "b": {"head": dict(r=spring(f, 1, -4, 10, .25)),
                      "hat": dict(z=max(0, spring(f, 0, .32, 11, .3)), r=spring(f, 1, 8, 10, .25)),
                      "fiddle": dict(r=spring(f, 1, 3, 9, .3)),
                      "bow": bow(spring(f, 0, .22, 8, .3))}}

    def hit(self, f, n):
        env = win(f, 4, 38)
        lean = cr(f, [(0, 0), (4, -.4), (9, 1), (36, 1), (44, 0), (46, 0)])
        beat = math.sin(2 * math.pi * f / 14)
        return {"base": dict(sz=1 + .03 * max(0, math.sin(2 * math.pi * f / 7)) * env, r=-2 * lean),
                "b": {"head": dict(r=5 * beat * env + 4 * lean),
                      "hat": dict(z=.22 * max(0, beat) * env + max(0, spring(f, 38, .2, 10, .3)),
                                  r=-3 * beat * env + spring(f, 38, 9, 10, .25)),
                      "fiddle": dict(r=2.5 * math.sin(2 * math.pi * f / 14 + .5) * env + 2 * lean),
                      "bow": bow(.32 * math.sin(2 * math.pi * f / 7) * env + spring(f, 38, .15, 8, .3))}}

    def appear(self, f, n):
        g = back_out(f / 12)
        tip = cr(f, [(0, 0), (9, 0), (13, 1), (17, 1), (22, 0), (24, 0)])
        return {"base": dict(z=-2.5 * (1 - ease_out(f / 10)), sz=max(.05, g), sx=.85 + .15 * clamp(g, 0, 1.2)),
                "b": {"bow": dict(r=40 * (1 - back_out(clamp((f - 4) / 12)))),
                      "hat": dict(r=16 * tip, z=.15 * tip)}}

    def fx(self, clip, rng):
        hx, hz = self.HOLE
        sx, sz = self.STRINGS
        if clip == "hit":
            out = []
            for i, f0 in enumerate(range(6, 35, 4)):
                out.append(dict(kind=["note", "note2", "note_gold"][i % 3], f0=f0, f1=f0 + 20, front=True,
                                path=rise(hx + rng.uniform(-.3, .3), hz + .3, rng.uniform(1.4, 3.0), rng.uniform(2.6, 3.8),
                                          .8, 1.4, .3, rng.uniform(0, 6))))
            for f0 in (11, 18, 25, 32):
                out.append(dict(kind=rng.choice(["spark_gold", "twinkle"]), f0=f0, f1=f0 + 8, front=True,
                                path=pop(sx + rng.uniform(-.3, .3), sz + rng.uniform(-.2, .2), .2, .9, 90, .1)))
            out.append(dict(kind="string", f0=37, f1=46, front=True,
                            path=arc(sx + .8, sz + .3, 3.0, 5.0, -14, .7, 1.2, -300, (0, .6), .3)))
            out += burst(rng, ["hay"], 4, -1.0, 3.6, 14, 34, (2, 4), 2.0, (.8, .6), -10.0)
            return out
        if clip == "land":
            return burst(rng, ["hay"], 3, -1.2, 3.4, 1, 12, (2, 3.5), 1.5, (.7, .5), -12.0)
        if clip == "appear":
            return [dict(kind=k, f0=12 + 2 * i, f1=24, front=True, path=rise(hx, hz + .3, 1.5 + i * .5, 2.6, .7, 1.2, .3, i))
                    for i, k in enumerate(["note", "note_gold"])]
        if clip == "idle":
            return [dict(kind="note2", f0=24, f1=64, front=True, path=rise(hx + .3, hz + .4, 2.0, 3.0, .7, 1.1, .25, 2))]
        return []


# ------------------------------------------------------------------ H4 the Mechanical Bull

@spec("H4")
class Bull(Spec):
    """Rocks on its pole like a machine idling; lands with a slam and a snort; wins by BUCKING (hard mechanical
    reversals, head shaking, tail whipping, hay and dust flying); appears charging in from the left and skidding."""
    bones = {
        "body": dict(head=(493, 730), tail=(493, 520), poly=[(0, 0), (1024, 0), (1024, 1024), (0, 1024)],
                     minus=dict(colours=["#91919a", "#a3a4ab", "#acacb3"], tol=.05,
                                within=[(340, 700), (660, 700), (660, 1024), (340, 1024)], grow=5), blur=8),
        "head": dict(head=(600, 330), tail=(720, 160), parent="body",
                     poly=[(420, 20), (600, 15), (930, 30), (930, 330), (860, 400), (700, 420), (600, 410), (520, 340),
                           (440, 300), (420, 200)], blur=14),
        "tail": dict(head=(140, 590), tail=(190, 380), parent="body",
                     poly=[(60, 420), (100, 320), (160, 300), (260, 320), (260, 400), (200, 430), (160, 500), (150, 590),
                           (100, 610), (70, 520)], blur=10),
        "fore": dict(head=(640, 470), tail=(800, 640), parent="body",
                     poly=[(640, 420), (760, 400), (890, 470), (900, 650), (830, 700), (700, 680), (640, 600)], blur=12),
    }
    NOSE = U(800, 330)
    HOOVES = [U(130, 960), U(300, 925)]
    BASE = U(493, 1000)

    def idle(self, f, n):
        t = f / n
        return {"b": {"body": dict(r=3 * wave(t)),
                      "head": dict(r=2 * wave(t, 2, .2)),
                      "tail": dict(r=8 * wave(t, 2, -.1)),
                      "fore": dict(r=4 * wave(t, 1, -.15))}}

    def land(self, f, n):
        return {"base": squash_land(f, 1.2),
                "b": {"body": dict(r=spring(f, 0, -7, 10, .25)),
                      "head": dict(r=spring(f, 1, 6, 9, .25)),
                      "tail": dict(r=spring(f, 1, 16, 10, .2)),
                      "fore": dict(r=spring(f, 1, -10, 9, .25))}}

    BUCK = [(0, 0), (4, -4), (9, 13), (15, -11), (21, 10), (27, -8), (33, 5), (39, -2), (46, 0)]

    def hit(self, f, n):
        buck = cr(f, self.BUCK)
        e = win(f, 6, 38)
        return {"base": dict(sz=1 + .03 * math.sin(2 * math.pi * f / 12) * e),
                "b": {"body": dict(r=buck),
                      "head": dict(r=5 * math.sin(f * 1.6) * win(f, 8, 36) - .3 * buck),
                      "tail": dict(r=22 * math.sin(f * .8) * win(f, 4, 40)),
                      "fore": dict(r=-.9 * buck + 4 * math.sin(f * 1.1) * e)}}

    def appear(self, f, n):
        t = clamp(f / 12)
        k = .3 + .7 * ease_out(clamp(f / 10))      # charges in small from the left, inside the cell
        q = ring(f, 12, .1, 7, .3) if f >= 12 else 0
        return {"base": dict(x=-2.6 * (1 - ease_out(t)), sx=k * (1 + q), sz=k * (1 - q)),
                "b": {"body": dict(r=-10 * (1 - ease_out(t)) + spring(f, 12, 12, 10, .25)),
                      "head": dict(r=spring(f, 13, -8, 9, .25)),
                      "tail": dict(r=20 * (1 - t) + spring(f, 12, 18, 10, .2))}}

    def fx(self, clip, rng):
        nx, nz = self.NOSE
        out = []
        if clip == "hit":
            for f0 in (8, 20):
                out += puffs(nx + .3, nz - .2, f0, 1, 1.4, "steam", (.6, 1.6))
            for f0 in (15, 27):
                for hx, hz in self.HOOVES:
                    out += puffs(hx, hz, f0, 1, -1.2, "puff", (.8, 2.0))
                out += puffs(self.BASE[0], self.BASE[1], f0, 2, 1.3, "puff", (.8, 1.9))
            out += burst(rng, ["hay"], 7, -1.5, 1.0, 9, 32, (3, 6), 3.0, (1.0, .8), -12.0)
            return out
        if clip == "land":
            for hx, hz in self.HOOVES:
                out += puffs(hx, hz, 0, 1, -1.0, "puff", (.7, 1.7), 12)
            out += puffs(nx + .3, nz - .2, 2, 1, 1.2, "steam", (.5, 1.3), 12)
            return out
        if clip == "appear":
            for f0 in (2, 6, 10):
                out += puffs(self.HOOVES[0][0] - 7 * (1 - ease_out(f0 / 12)), self.HOOVES[0][1], f0, 1, -1.2, "puff",
                             (.8, 1.8), min(24, f0 + 12))
            out += puffs(nx + .3, nz - .2, 13, 1, 1.4, "steam", (.6, 1.5), 24)
            return out
        if clip == "idle":
            return puffs(nx + .3, nz - .2, 40, 1, 1.1, "steam", (.4, 1.1), 56)
        return []


# ------------------------------------------------------------------ H5 Nashville Hot Chicken

FLAMES = (("flameL", 0.0), ("flameC", 2.1), ("flameR", 4.3))


@spec("H5")
class HotChicken(Spec):
    """Flames licking, the pickles bobbing; lands with a splat (crumbs fly, the pickle stack hops); wins by catching
    fire (flames flare and roar, the chicken shakes, sauce flies, a red heat glow throbs); appears dropping in and
    igniting one flame after another."""
    bones = {
        "flameL": dict(head=(250, 480), tail=(230, 150)),                 # the flames are rigid pieces on these
        "flameR": dict(head=(760, 480), tail=(790, 150)),
        "chicken": dict(head=(520, 860), tail=(520, 520), colours=["#d72d12"], tol=.05,
                        within=[(20, 470), (1010, 470), (1010, 880), (20, 880)], grow=6, blur=14),
        "pickles": dict(head=(480, 620), tail=(480, 300), parent="chicken",
                        colours=["#cbbe0b", "#a09802", "#9e9702", "#fc2864", "#e3974e", "#9f9802", "#a29a02", "#9f9702"],
                        tol=.05, within=[(240, 240), (700, 240), (700, 640), (240, 640)], grow=6, blur=8),
        "flameC": dict(head=(515, 290), tail=(515, 50), parent="pickles"),
    }
    # each flame is cut out whole (fill, outline and its thin ink tips) so it can shrink to nothing and flare up
    # without dragging the art round it; the pickles, the pick and the chicken are kept out of the cut
    _NOT = dict(colours=["#cbbe0b", "#a09802", "#9e9702", "#fc2864", "#e3974e", "#d72d12"], tol=.06, grow=12)
    pieces = {
        "flameL": dict(colours=["#fdb802"], tol=.05, within=[(100, 90), (410, 90), (410, 500), (100, 500)], grow=8,
                       ink=36, minus=_NOT, clear=True, bone="flameL"),
        "flameR": dict(colours=["#fdb802"], tol=.05, within=[(610, 90), (940, 90), (940, 500), (610, 500)], grow=8,
                       ink=36, minus=_NOT, clear=True, bone="flameR"),
        "flameC": dict(colours=["#fdb902"], tol=.05, within=[(410, 0), (650, 0), (650, 300), (410, 300)], grow=8,
                       ink=36, minus=_NOT, clear=True, bone="flameC"),
    }
    lights = {"heat": dict(file="glow_red", size=12.5, at=(512, 520)),
              "warm": dict(file="glow_gold", size=9.0, at=(512, 300))}
    BASES = {"flameL": U(250, 470), "flameC": U(515, 285), "flameR": U(760, 470)}

    def idle(self, f, n):
        t = f / n
        b = {}
        for name, ph in FLAMES:
            w1, w2 = lflick(t, ph), lflick(t, ph + 1.3)
            b[name] = dict(sy=1 + .08 * w1, sx=1 - .04 * w1 + .03 * w2, r=4 * lflick(t, ph + 2.6))
        b["chicken"] = dict(sy=1 + .012 * wave(t, 2))
        b["pickles"] = dict(z=.02 * wave(t, 2, .3))
        return {"b": b, "lt": {"heat": dict(a=.22 + .08 * wave(t, 3)), "warm": dict(a=.15 + .05 * wave(t, 5))}}

    def land(self, f, n):
        b = {name: dict(sy=1 + ring(f, 0, -.4, 10, .25), sx=1 + ring(f, 0, .15, 10, .25), r=spring(f, 1, 6 - 3 * i, 9, .25))
             for i, (name, ph) in enumerate(FLAMES)}
        b["chicken"] = dict(sy=1 + ring(f, 0, -.12, 8, .3), sx=1 + ring(f, 0, .06, 8, .3))
        b["pickles"] = dict(z=max(0, spring(f, 0, .45, 14, .22)), r=spring(f, 1, 7, 10, .25))
        return {"base": squash_land(f, 1.3), "b": b, "lt": {"heat": dict(a=.25 + .4 * decay(f, 2, .3))}}

    def hit(self, f, n):
        env = cr(f, [(0, 0), (5, -.25), (10, 1), (36, 1), (44, 0), (46, 0)])
        b = {}
        for name, ph in FLAMES:
            b[name] = dict(sy=1 + .36 * env + .08 * flick(f, ph) * (.3 + env), sx=1 + .12 * env + .04 * flick(f, ph + 1),
                           r=5 * flick(f, ph + 2) * (.5 + env))
        b["chicken"] = dict(x=.05 * math.sin(f * 2.3) * env, r=2 * math.sin(f * 1.9) * env,
                            sy=1 + .03 * math.sin(f * 1.3) * env)
        b["pickles"] = dict(z=max(0, spring(f, 8, .4, 12, .25)) + max(0, spring(f, 22, .3, 12, .25)),
                            r=spring(f, 8, 10, 10, .2))
        return {"base": dict(sz=1 + .03 * env * math.sin(f * .9)), "b": b,
                "lt": {"heat": dict(a=.9 * env * (.85 + .15 * math.sin(f * 1.7)), s=1 + .15 * env),
                       "warm": dict(a=.7 * env, s=1 + .2 * env)}}

    def appear(self, f, n):
        a = 1 - ease_in(f / 7) if f < 7 else 0.0
        k = 1 - .8 * a                     # falls in from a little above, growing (the cell never clips it)
        sq = ring(f, 7, .2, 8, .3) if f >= 7 else 0.0
        b = {}
        for (name, ph), f0 in zip(FLAMES, (10, 13, 16)):
            g = max(.02, back_out(clamp((f - f0) / 6)))
            b[name] = dict(sx=g, sy=g)
        return {"base": dict(z=2.4 * a, sz=k * (1 - sq), sx=k * (1 + .6 * sq)), "b": b,
                "lt": {"heat": dict(a=.3 * clamp((f - 10) / 8))}}

    def fx(self, clip, rng):
        out = []
        if clip == "hit":
            for i in range(7):
                x, z = U(rng.uniform(200, 820), 540)
                f0 = 8 + i * 4
                out.append(dict(kind="flame", f0=f0, f1=f0 + 16, front=True,
                                path=rise(x, z, rng.uniform(-.8, .8), rng.uniform(3, 4.2), .8, 1.3, .25, i)))
            out += burst(rng, ["sauce"], 5, 0, -.3, 9, 30, (4, 7), 3.0, (.9, .7), -14.0, (math.pi * .05, math.pi * .95), 2.5)
            for i in range(3):
                x, z = U(300 + 200 * i, 560)
                out.append(dict(kind="steam", f0=34 + i * 2, f1=46, front=True, path=rise(x, z, .4, 2.5, .8, 1.8, .2, i)))
            return out
        if clip == "land":
            return burst(rng, ["crumb", "crumb_bread", "crumb"], 6, 0, -1.5, 0, 12, (4, 7), 2.5, (.8, .6), -16.0,
                         (0, math.pi), 3.5) + burst(rng, ["sauce"], 2, 0, -.5, 1, 12, (3, 5), 3.0, (.7, .6), -16.0,
                                                    (math.pi * .2, math.pi * .8), 2.0)
        if clip == "appear":
            out = burst(rng, ["crumb", "crumb_bread"], 6, 0, -2.0, 7, 20, (4, 6), 2.0, (.8, .6), -16.0, (0, math.pi), 3.5)
            for (name, ph), f0 in zip(FLAMES, (10, 13, 16)):
                x, z = self.BASES[name]
                out.append(dict(kind="spark_gold", f0=f0, f1=f0 + 8, front=True, path=pop(x, z, .2, 1.2, 90, .1)))
            return out
        if clip == "idle":
            x, z = U(520, 520)
            return [dict(kind="steam", f0=10, f1=50, front=True, path=rise(x, z, .3, 2.5, .6, 1.4, .2, 1))]
        return []


# ------------------------------------------------------------------ H6 the Rhinestone Boot

ROWEL = 360.0 / 7                             # the rowel is a 7-point star: it repeats every 51.4 degrees


@spec("H6")
class Boot(Spec):
    """Taps heel-and-toe with the spur turning; lands with a stomp and a ring of dust; wins with a line-dance (toe up,
    stomp, heel up, stomp, a twist, a last big stomp), the rowel whirring and the rhinestones sparkling; appears
    dropping heel-first."""
    bones = {
        "shaft": dict(head=(430, 740), tail=(430, 90),
                      poly=[(250, 0), (720, 0), (700, 560), (660, 720), (290, 730), (260, 500)], blur=40),
        "rowel": dict(head=(200, 788), tail=(200, 700)),
    }
    pieces = {"rowel": dict(radial=dict(c=(200, 788), n=7, src_deg=183, r_in=23, r_out=100,
                                        keep=[(223, 756), (310, 756), (310, 822), (223, 822)],
                                        extend=(256, 198, 754, 824)), bone="rowel")}
    STONES = [U(493, 275), U(384, 410), U(576, 410), U(493, 499)]
    STAR = U(493, 397)
    HEEL, TOE, SPUR = U(300, 990), U(880, 985), U(200, 788)
    STOMPS = (7, 15, 35)

    def idle(self, f, n):
        t = f / n
        return {"base": dict(r=1.5 * wave(t, 2)),
                "b": {"shaft": dict(r=1.5 * wave(t, 2, -.12)), "rowel": dict(r=-2 * ROWEL * t)}}

    def land(self, f, n):
        return {"base": squash_land(f, 1.3),
                "b": {"shaft": dict(r=spring(f, 0, -6, 10, .25)), "rowel": dict(r=-2 * ROWEL * ease_out(f / 10))}}

    def hit(self, f, n):
        r = cr(f, [(0, 0), (3, 7), (7, 0), (11, -5), (15, 0), (19, 0), (23, 6), (26, -6), (29, 5), (32, -3), (35, 0),
                   (46, 0)])
        sq = sum(max(0.0, spring(f, s, .12 if s != 35 else .16, 8, .35)) for s in self.STOMPS)
        z = .25 * win(f, 1, 5) + .2 * win(f, 9, 13) + .35 * win(f, 30, 33)
        return {"base": dict(r=r, z=z, sz=1 - sq, sx=1 + .6 * sq),
                "b": {"shaft": dict(r=sum(spring(f, s, -7, 10, .25) for s in self.STOMPS) - .4 * r),
                      "rowel": dict(r=-16 * ROWEL * ease_io(f / 42))}}

    def appear(self, f, n):
        a = 1 - ease_in(f / 8) if f < 8 else 0.0
        sq = max(0.0, spring(f, 8, .16, 8, .35))
        g = 1 - .8 * a
        return {"base": dict(z=2.4 * a, r=-12 * a, sz=g * (1 - sq), sx=g * (1 + .6 * sq)),
                "b": {"shaft": dict(r=spring(f, 8, -7, 10, .25)), "rowel": dict(r=-4 * ROWEL * ease_out(f / 24))}}

    def fx(self, clip, rng):
        out = []
        hx, hz = self.HEEL
        tx, tz = self.TOE
        if clip == "hit":
            for s in self.STOMPS:
                out += puffs(hx, hz, s, 1, -1.3, "puff", (.8, 2.0)) + puffs(tx, tz, s, 1, 1.3, "puff", (.8, 2.0))
                out += burst(rng, ["spark_gold"], 2, self.SPUR[0], self.SPUR[1], s, s + 10, (3, 5), 2.0, (.7, .4), -10.0)
            for (x, z), f0 in zip(self.STONES, (10, 16, 22, 28)):
                out.append(dict(kind="twinkle", f0=f0, f1=f0 + 10, front=True, path=pop(x, z, .2, 1.0, 90, .15)))
            out.append(dict(kind="twinkle_gold", f0=19, f1=33, front=True, path=pop(*self.STAR, .3, 2.0, 60, .3)))
            out += burst(rng, ["rhinestone"], 3, 0, 0, 35, 46, (3, 6), 3.0, (.7, .5), -14.0, (math.pi * .1, math.pi * .9), 1.5)
            return out
        if clip == "land":
            return puffs(hx, hz, 0, 1, -1.2, "puff", (.7, 1.8), 12) + puffs(tx, tz, 0, 1, 1.2, "puff", (.7, 1.8), 12) + \
                [dict(kind="spark_gold", f0=1, f1=9, front=True, path=pop(*self.SPUR, .2, .9, 90, .1))]
        if clip == "appear":
            return puffs(hx, hz, 8, 1, -1.3, "puff", (.8, 2.0), 22) + puffs(tx, tz, 8, 1, 1.3, "puff", (.8, 2.0), 22) + \
                [dict(kind="twinkle_gold", f0=12, f1=23, front=True, path=pop(*self.STAR, .3, 1.6, 60, .3))]
        if clip == "idle":
            return [dict(kind="twinkle", f0=14, f1=26, front=True, path=pop(*self.STONES[0], .15, .8, 80, .2)),
                    dict(kind="twinkle_gold", f0=44, f1=58, front=True, path=pop(*self.STAR, .2, 1.3, 60, .3))]
        return []


# ------------------------------------------------------------------ H7 the Banjo

@spec("H7")
class Banjo(Spec):
    """Sways with the neck lagging; lands with a thunk and a twanging neck; wins with three strums and a roll (the
    drum head pulses, the strings light up gold on every stroke, notes fly, a last twang at the pegs); appears
    spinning in like it was tossed to you."""
    bones = {
        "neck": dict(head=(530, 600), tail=(770, 160),
                     poly=[(440, 560), (690, 40), (910, 30), (925, 270), (650, 620), (570, 660)], blur=26),
        "peghead": dict(head=(760, 190), tail=(830, 60), parent="neck",
                        poly=[(620, 10), (920, 10), (935, 280), (700, 290), (640, 180)], blur=12),
        "drum": dict(head=(397, 819), tail=(397, 640), poly=circ(397, 819, 228), blur=14),
    }
    overlays = {"strings": dict(colours=["#d6d5d6"], tol=.04, grow=1, paint="#fff6e0", glow=("#ffc65a", 6, 1.7))}
    DRUM = U(397, 760)
    PEGS = U(790, 120)
    STRUMS = (6, 13, 20)
    ROLL = (27, 29, 31, 33, 35)

    def idle(self, f, n):
        t = f / n
        return {"mid": dict(r=2 * wave(t)),
                "b": {"neck": dict(r=1.5 * wave(t, 1, -.12)), "peghead": dict(r=2 * wave(t, 1, -.25)),
                      "drum": dict(sx=1 + .008 * wave(t, 4), sy=1 + .008 * wave(t, 4))}}

    def land(self, f, n):
        d = 1 + ring(f, 0, .05, 6, .3)
        return {"base": squash_land(f),
                "b": {"neck": dict(r=spring(f, 0, 7, 10, .25)), "peghead": dict(r=spring(f, 1, 10, 9, .25)),
                      "drum": dict(sx=d, sy=d)},
                "ov": {"strings": .6 * decay(f, 0, .3)}}

    def hit(self, f, n):
        p = min(1.0, sum(decay(f, s, .3) for s in self.STRUMS) + .6 * sum(decay(f, s, .5) for s in self.ROLL))
        d = 1 + .06 * p
        return {"base": dict(sz=1 - .03 * p, sx=1 + .02 * p),
                "mid": dict(r=sum(spring(f, s, 3, 8, .3) for s in self.STRUMS) + 1.5 * math.sin(f * 1.5) * win(f, 26, 36)),
                "b": {"neck": dict(r=sum(spring(f, s + 1, -5, 9, .25) for s in self.STRUMS)),
                      "peghead": dict(r=spring(f, 37, 14, 9, .2)),
                      "drum": dict(sx=d, sy=d)},
                "ov": {"strings": p}}

    def appear(self, f, n):
        g = max(.05, back_out(f / 12))
        return {"mid": dict(r=-200 * (1 - ease_out(f / 16)), sx=g, sz=g),
                "b": {"neck": dict(r=spring(f, 14, 8, 10, .25))},
                "ov": {"strings": decay(f, 16, .3)}}

    def fx(self, clip, rng):
        dx, dz = self.DRUM
        out = []
        if clip == "hit":
            for s in self.STRUMS:
                for i in range(3):
                    out.append(dict(kind=["note", "note2", "note_gold"][i], f0=s, f1=s + 18, front=True,
                                    path=rise(dx + rng.uniform(-.6, .6), dz, rng.uniform(-2.5, 2.5), rng.uniform(2.5, 3.6),
                                              .8, 1.3, .3, rng.uniform(0, 6))))
            for s in self.ROLL[::2]:
                out.append(dict(kind="note_gold", f0=s, f1=s + 12, front=True,
                                path=rise(dx, dz, rng.uniform(-2, 2), 2.6, .6, 1.0, .3, s)))
            out += [dict(kind="twinkle", f0=38 + i * 2, f1=46, front=True,
                         path=pop(self.PEGS[0] + rng.uniform(-.6, .6), self.PEGS[1] + rng.uniform(-.4, .4), .2, .9, 90, .1))
                    for i in range(3)]
            return out
        if clip == "land":
            return [dict(kind="twinkle", f0=2, f1=11, front=True, path=pop(*self.PEGS, .2, .9, 80, .15))]
        if clip == "appear":
            return [dict(kind=k, f0=16, f1=24, front=True, path=rise(dx, dz, -1.5 + 3 * i, 2.4, .7, 1.1, .3, i))
                    for i, k in enumerate(["note", "note_gold"])]
        if clip == "idle":
            return [dict(kind="note", f0=26, f1=64, front=True, path=rise(dx + .5, dz + .5, -1.6, 3.0, .6, 1.0, .3, 2))]
        return []


# ------------------------------------------------------------------ L1 the Lucky Horseshoe

@spec("L1")
class Horseshoe(Spec):
    """Rocks gently; lands with a clank, rocking on its curve and kicking sparks; wins with a lucky flip (a spin
    round its upright axis with a hop, a gold shine sweeping across); appears tossed in like a ringer."""
    lights = {"glow": dict(file="glow_gold", size=9.0, at=(512, 560))}
    tier = "low"
    BOTTOM = U(512, 930)

    def idle(self, f, n):
        t = f / n
        return {"mid": dict(r=3 * wave(t)), "base": dict(z=.03 * wave(t, 2))}

    def land(self, f, n):
        return {"base": dict(r=spring(f, 0, 8, 10, .25), **squash_land(f, 1.1))}

    def hit(self, f, n):
        ph = ease_io(clamp((f - 4) / 26))
        sq = ring(f, 30, .1, 7, .3) if f >= 30 else 0.0
        return {"mid": dict(sx=max(.06, abs(math.cos(2 * math.pi * ph)))),
                "base": dict(z=.9 * math.sin(math.pi * ph), r=spring(f, 30, 7, 10, .25), sz=1 - sq, sx=1 + .6 * sq),
                "lt": {"glow": dict(a=.8 * win(f, 8, 34), s=1 + .15 * math.sin(f * .5))}}

    def appear(self, f, n):
        t = clamp(f / 14)
        sq = ring(f, 14, .12, 7, .3) if f >= 14 else 0.0
        g = .25 + .75 * ease_out(clamp(f / 9))     # tossed in small from the upper left, never past the cell edge
        return {"base": dict(x=-2.2 * (1 - t), z=2.6 * (1 - t) ** 2, r=spring(f, 14, 10, 10, .25), sz=g * (1 - sq),
                             sx=g * (1 + .6 * sq)),
                "mid": dict(r=360 * (1 - ease_out(t)))}

    def fx(self, clip, rng):
        bx, bz = self.BOTTOM
        if clip == "hit":
            out = [dict(kind="glint", f0=33, f1=45, front=True, path=glide(-3.0, 3.0, 3.0, -3.0, 4.0, -45, .9))]
            for i, f0 in enumerate((10, 15, 20, 25)):
                a = i * math.pi / 2 + .6
                out.append(dict(kind="twinkle_gold" if i % 2 else "twinkle", f0=f0, f1=f0 + 10, front=True,
                                path=pop(math.cos(a) * 4, math.sin(a) * 4, .2, 1.1, 80, .15)))
            return out + burst(rng, ["spark_gold"], 4, bx, bz, 30, 42, (3, 6), 3.0, (.8, .4), -12.0, (0, math.pi))
        if clip == "land":
            return burst(rng, ["spark_gold"], 3, bx, bz, 0, 10, (3, 5), 2.5, (.7, .3), -14.0, (0, math.pi))
        if clip == "appear":
            return burst(rng, ["spark_gold"], 4, bx, bz, 14, 24, (3, 5), 2.5, (.8, .4), -14.0, (0, math.pi))
        if clip == "idle":
            return [dict(kind="glint", f0=30, f1=44, front=True, path=glide(-2.5, 2.5, 2.5, -2.5, 3.0, -45, .6))]
        return []


# ------------------------------------------------------------------ L3 the Guitar Pick

@spec("L3")
class Pick(Spec):
    """Wobbles; lands with a flick; wins by strumming (swinging hard both ways, the point sparking on every stroke,
    its star glinting); appears flicked in, spinning."""
    tier = "low"
    TIP = U(512, 930)
    STARC = U(508, 440)

    def idle(self, f, n):
        t = f / n
        return {"mid": dict(r=4 * wave(t)), "base": dict(z=.03 * wave(t, 2))}

    def land(self, f, n):
        return {"base": squash_land(f), "mid": dict(r=spring(f, 0, 12, 9, .28))}

    def hit(self, f, n):
        r = cr(f, [(0, 0), (5, -18), (10, 24), (15, -18), (20, 14), (26, -8), (34, 3), (46, 0)])
        return {"mid": dict(r=r, x=-.012 * r), "base": dict(sz=1 + .02 * math.cos(f * 1.25) * win(f, 4, 26))}

    def appear(self, f, n):
        g = max(.05, back_out(f / 12))
        return {"mid": dict(r=540 * (1 - ease_out(f / 16)), sx=g, sz=g), "base": dict(x=3 * (1 - ease_out(f / 14)))}

    def fx(self, clip, rng):
        tx, tz = self.TIP
        if clip == "hit":
            out = [dict(kind="spark_gold", f0=f0, f1=f0 + 8, front=True, path=pop(tx + s, tz + .2, .2, 1.1, 90, .1))
                   for f0, s in ((10, 1.2), (15, -1.2), (20, .9))]
            out.append(dict(kind="twinkle", f0=24, f1=38, front=True, path=pop(*self.STARC, .3, 2.0, 60, .3)))
            out += [dict(kind=k, f0=8 + 6 * i, f1=30 + 6 * i, front=True,
                         path=rise(1.5 * (i - 1), 3.0, rng.uniform(-1, 1), 2.4, .7, 1.1, .3, i))
                    for i, k in enumerate(["note", "note_gold", "note2"])]
            return out
        if clip == "land":
            return [dict(kind="spark_gold", f0=0, f1=8, front=True, path=pop(tx, tz, .2, .9, 90, .1))]
        if clip == "appear":
            return burst(rng, ["spark_gold", "twinkle"], 4, 0, 0, 14, 24, (3, 6), 1.0, (.8, .4), -8.0, (0, 2 * math.pi), 3.0)
        if clip == "idle":
            return [dict(kind="twinkle", f0=36, f1=50, front=True, path=pop(*self.STARC, .2, 1.2, 60, .3))]
        return []


# ------------------------------------------------------------------ L4 the Harmonica

@spec("L4")
class Harmonica(Spec):
    """Bobs; lands with a thunk; wins being played (sliding along the lips, a vibrato shiver, notes rising and puffs
    of breath out the end); appears sliding in from the side."""
    tier = "low"
    END = U(960, 470)
    TOP = U(512, 330)

    def idle(self, f, n):
        t = f / n
        return {"mid": dict(r=2 * wave(t)), "base": dict(z=.03 * wave(t, 2))}

    def land(self, f, n):
        return {"base": squash_land(f), "mid": dict(r=spring(f, 0, 6, 9, .28))}

    def hit(self, f, n):
        e = win(f, 4, 40)
        return {"base": dict(x=.35 * math.sin(2 * math.pi * f / 16) * e),
                "mid": dict(r=3 * math.sin(2 * math.pi * f / 16 + 1) * e, sx=1 + .025 * math.sin(f * 2.6) * e)}

    def appear(self, f, n):
        sq = ring(f, 12, .12, 7, .3) if f >= 12 else 0.0
        g = .3 + .7 * ease_out(clamp(f / 10))      # slides in small from the right, inside the cell
        return {"base": dict(x=2.4 * (1 - ease_out(f / 12)), sx=g, sz=g), "mid": dict(sx=1 + sq, sz=1 - .5 * sq)}

    def fx(self, clip, rng):
        ex, ez = self.END
        tx, tz = self.TOP
        if clip == "hit":
            out = [dict(kind=["note", "note2", "note_gold"][i % 3], f0=6 + 5 * i, f1=26 + 5 * i if 26 + 5 * i <= 46 else 46,
                        front=True, path=rise(tx + rng.uniform(-2, 2), tz, rng.uniform(-1, 1), 2.6, .7, 1.2, .3, i))
                   for i in range(6)]
            for f0 in (8, 16, 24, 32):
                out += puffs(ex + .3, ez, f0, 1, 1.6, "steam", (.5, 1.4))
            return out
        if clip == "land":
            return puffs(ex + .2, ez, 1, 1, 1.2, "steam", (.4, 1.1), 12)
        if clip == "appear":
            return [dict(kind="note", f0=12, f1=24, front=True, path=rise(tx, tz, .5, 2.2, .7, 1.1, .3, 1))]
        if clip == "idle":
            return puffs(ex + .2, ez, 36, 1, 1.2, "steam", (.4, 1.0), 54)
        return []


# ------------------------------------------------------------------ M the Gold Record

@spec("M")
class GoldRecord(Spec):
    """Spins like it is on the turntable; lands dropping onto the platter (a coin-wobble and a spin); wins spinning
    up with gold rays; 'multi' (a multiplier applied) whips round three times with a flash; appears flipping in."""
    clips = dict(CLIPS, multi=40)
    lights = {"rays": dict(file="rays_gold", size=13.4, at=(512, 512)),
              "glow": dict(file="glow_gold", size=11.0, at=(512, 512))}

    def idle(self, f, n):
        return {"mid": dict(r=-360 * f / n)}

    def land(self, f, n):
        return {"base": squash_land(f), "mid": dict(r=-360 * ease_out(f / 12), sx=1 - abs(ring(f, 0, .2, 6, .3)))}

    def hit(self, f, n):
        s = 1 + .1 * win(f, 6, 34)
        return {"mid": dict(r=-720 * ease_io(f / 40), sx=s, sz=s),
                "lt": {"rays": dict(a=.8 * win(f, 4, 40), r=60 * f / 46, s=.9 + .2 * win(f, 6, 34)),
                       "glow": dict(a=.7 * win(f, 4, 40) * (.8 + .2 * math.sin(f * .7)), s=1.1)}}

    def multi(self, f, n):
        s = cr(f, [(0, 1), (4, .9), (10, 1.22), (18, 1.08), (26, 1.15), (34, 1.0), (40, 1.0)])
        return {"mid": dict(r=-1080 * ease_io(f / 36), sx=s, sz=s),
                "lt": {"rays": dict(a=win(f, 6, 34), s=.6 + .6 * ease_out(clamp((f - 6) / 10)), r=90 * f / 40),
                       "glow": dict(a=min(1.0, .4 + decay(f, 10, .15)) * win(f, 4, 36), s=1.2)}}

    def appear(self, f, n):
        k = 1 - ease_out(f / 16)
        return {"mid": dict(sx=max(.04, abs(math.cos(2 * math.pi * k))) * max(.05, back_out(f / 10)),
                            sz=max(.05, back_out(f / 10)), r=-360 * (1 - ease_out(f / 20)))}

    def fx(self, clip, rng):
        if clip == "hit":
            return burst(rng, ["spark_gold", "twinkle_gold", "note_gold"], 9, 0, 0, 8, 34, (4, 7), 2.0, (1.0, .6), -8.0,
                         (0, 2 * math.pi), 3.5)
        if clip == "multi":
            return burst(rng, ["confetti_gold", "spark_gold", "twinkle_gold"], 14, 0, 0, 10, 38, (5, 9), 2.0, (1.0, .7),
                         -10.0, (0, 2 * math.pi), 3.0)
        if clip == "land":
            return burst(rng, ["spark_gold"], 3, 0, -4.2, 0, 10, (3, 5), 2.0, (.7, .3), -14.0, (0, math.pi))
        if clip == "appear":
            return burst(rng, ["twinkle_gold"], 5, 0, 0, 12, 24, (3, 6), 1.0, (.9, .4), -6.0, (0, 2 * math.pi), 3.5)
        return []


# ------------------------------------------------------------------ BS the FS marquee star (bonus scatter)

FS_LETTERS = [(180, 320), (840, 320), (840, 810), (180, 810)]


@spec("BS")
class FSStar(Spec):
    """A Broadway marquee star: bulbs chasing round its edge, the FS neon buzzing, gold rays turning behind and a pink
    glow breathing - the bonus symbol is the brightest thing on the board. Lands with every bulb flashing and the
    neon popping on; wins (the trigger) with a crouch, a big pop and the letters thumping to the beat under bursts
    of stars; appears from dark: the star swells in, the neon flickers on, the bulbs light in sequence."""
    bones = {"fs": dict(head=(512, 580), tail=(512, 380), colours=["#fc248f", "#fefdfe"], tol=.06, within=FS_LETTERS,
                        grow=6, blur=12)}
    overlays = dict(
        {"neon": dict(colours=["#fc248f", "#fefdfe"], tol=.06, within=FS_LETTERS, grow=2, paint="#ff6cbd",
                      glow=("#ff3fa0", 16, 1.5)),
         "neon_off": dict(colours=["#fc248f", "#fefdfe"], tol=.06, within=FS_LETTERS, grow=2, paint="#6e2448")},
        **{f"b{j}": dict(colours=["#fdedbd"], tol=.05, min_area=150, group=(512, 540, 3, j), grow=2, paint="#fffbe6",
                         glow=("#ffc04a", 8, 1.8)) for j in range(3)})
    lights = {"rays": dict(file="rays_gold", size=13.4, at=(512, 540)),
              "glow": dict(file="glow_pink", size=12.5, at=(512, 540)),
              "halo": dict(file="glow_gold", size=10.0, at=(512, 540))}
    tier = "bonus"

    def rest(self):
        """the marquee is never dark on the board: neon and every bulb lit, a soft glow and faint rays behind"""
        return {"ov": {"neon": 1.0, "b0": 1.0, "b1": 1.0, "b2": 1.0},
                "lt": {"glow": {"a": .45}, "halo": {"a": .3}, "rays": {"a": .25}}}

    def idle(self, f, n):
        t = f / n
        fl = {40: .25, 41: .9, 42: .35}.get(f, 1.0)
        return {"mid": dict(sx=1 + .012 * wave(t, 2), sz=1 + .012 * wave(t, 2)),
                "b": {"fs": dict(sx=1 + .02 * wave(t, 2, .25), sy=1 + .02 * wave(t, 2, .25))},
                "ov": dict(chase(f, 4), neon=fl),
                "lt": {"rays": dict(a=.4, r=30 * t), "glow": dict(a=.5 + .15 * wave(t, 2), s=1 + .04 * wave(t, 2)),
                       "halo": dict(a=.35)}}

    def land(self, f, n):
        bulbs = {f"b{j}": 1.0 for j in range(3)} if f < 6 else chase(f, 4)
        return {"base": squash_land(f, 1.1), "mid": dict(r=spring(f, 0, 6, 9, .28)),
                "b": {"fs": dict(sx=1 + spring(f, 0, .08, 8, .3), sy=1 + spring(f, 0, .08, 8, .3))},
                "ov": dict(bulbs, neon=1.0),
                "lt": {"rays": dict(a=.9 - .5 * f / 12, s=.7 + .4 * ease_out(f / 12)),
                       "glow": dict(a=.5 + .5 * decay(f, 0, .15), s=1.25 - .25 * f / 12), "halo": dict(a=.5)}}

    BEATS = (9, 21, 33)

    def hit(self, f, n):
        s = cr(f, [(0, 1), (4, .9), (9, 1.18), (14, 1.05), (21, 1.12), (26, 1.04), (33, 1.1), (40, 1.0), (46, 1.0)])
        b = pulses(f, self.BEATS, .3)
        pop_ = sum(spring(f, x, .1, 8, .3) for x in self.BEATS)
        strobe = .4 if f in self.BEATS else 1.0
        return {"mid": dict(sx=s, sz=s, r=spring(f, 8, 8, 10, .15)),
                "b": {"fs": dict(sx=1 + pop_, sy=1 + pop_)},
                "ov": dict(chase(f, 2), neon=strobe),
                "lt": {"rays": dict(a=.9, r=90 * f / 46, s=1.1 + .1 * b), "glow": dict(a=.7 + .3 * b, s=1.1 + .15 * b),
                       "halo": dict(a=.6 + .3 * b)}}

    NEON_ON = {10: 1, 11: 0, 12: 0, 13: 1, 14: .3, 15: 1}

    def appear(self, f, n):
        g = max(.04, back_out(clamp(f / 10)))
        neon = 0.0 if f < 10 else self.NEON_ON.get(f, 1.0)
        bulbs = {f"b{j}": (1.0 if f >= 12 + 2 * j else 0.0) for j in range(3)}
        if f >= 20:
            bulbs = chase(f, 3)
        ramp = clamp((f - 14) / 10)
        return {"mid": dict(sx=g, sz=g, r=-40 * (1 - ease_out(f / 12))),
                "ov": dict(bulbs, neon=neon, neon_off=1.0 - neon),
                "lt": {"rays": dict(a=.6 * ramp, s=.6 + .4 * ramp), "glow": dict(a=.6 * ramp + .3 * decay(f, 15, .2)),
                       "halo": dict(a=.4 * ramp)}}

    def fx(self, clip, rng):
        if clip == "hit":
            out = burst(rng, ["star", "twinkle_gold", "star_pink", "confetti_pink", "confetti_gold"], 14, 0, 0, 9, 40,
                        (5, 9), 2.0, (1.1, .7), -9.0, (0, 2 * math.pi), 3.0)
            for b in self.BEATS[1:]:
                out += burst(rng, ["twinkle_gold", "star"], 6, 0, 0, b, b + 13, (4, 7), 1.0, (.9, .4), -6.0,
                             (0, 2 * math.pi), 3.5)
            return out
        if clip == "land":
            return burst(rng, ["twinkle_gold", "star"], 6, 0, 0, 0, 12, (4, 7), 1.0, (.9, .4), -6.0, (0, 2 * math.pi), 3.5)
        if clip == "appear":
            return burst(rng, ["twinkle", "twinkle_gold", "star_pink"], 8, 0, 0, 15, 24, (5, 8), 1.0, (.9, .4), -6.0,
                         (0, 2 * math.pi), 3.0)
        return []


# ------------------------------------------------------------------ ES the XFS jukebox (extreme scatter)

XFS_LETTERS = [(150, 230), (830, 230), (830, 570), (150, 570)]
TUBES = {"tube_lo": 760, "tube_mid": 668, "tube_hi": 576}


def tubes_within(y0, y1):
    return [[(110, y0), (255, y0), (255, y1), (110, y1)], [(685, y0), (835, y0), (835, y1), (685, y1)]]


@spec("ES")
class Jukebox(Spec):
    """The extreme scatter is a jukebox that is ON: it bounces to the beat, its tubes fill with light bottom to top,
    bubbles rise in them, the arch glows pink and gold, the XFS neon hums blue and rays turn behind. Lands with a
    thump and every light flashing; wins (the trigger) kicking into a full song (bounce, tubes racing, the letters
    thumping, notes pouring out of the grille); appears powering up from dark, tube by tube."""
    bones = {
        "top": dict(head=(507, 215), tail=(507, 60), colours=["#b4b5c2"], tol=.04,
                    within=[(400, 40), (620, 40), (620, 225), (400, 225)], grow=6, blur=6),
        "xfs": dict(head=(490, 560), tail=(490, 280), colours=["#50a6ed", "#52a7ed", "#53a8ed", "#fdfdfe"], tol=.05,
                    within=XFS_LETTERS, grow=6, blur=12),
    }
    overlays = {
        "neon": dict(colours=["#50a6ed", "#52a7ed", "#53a8ed", "#fdfdfe"], tol=.05, within=XFS_LETTERS, grow=2,
                     paint="#7fdcff", glow=("#2fa8ff", 16, 1.5)),
        "neon_off": dict(colours=["#50a6ed", "#52a7ed", "#53a8ed", "#fdfdfe"], tol=.05, within=XFS_LETTERS, grow=2,
                         paint="#1f3f6a"),
        "arch": dict(colours=["#ff4fa0"], tol=.05, within=[(100, 60), (940, 60), (940, 560), (100, 560)], grow=1,
                     paint="#ff86c8", glow=("#ff4fa0", 10, 1.3)),
        "arch2": dict(colours=["#fdc203"], tol=.05, within=[(100, 60), (940, 60), (940, 520), (100, 520)], grow=1,
                      paint="#ffe27a", glow=("#ffc04a", 9, 1.3)),
        "tube_lo": dict(colours=["#f4e7c9", "#fdc003", "#fcbe02", "#fcbf03"], tol=.05, within=tubes_within(760, 900),
                        grow=1, paint="#ffbf4a", glow=("#ff9a2a", 9, 1.6)),
        "tube_mid": dict(colours=["#f4e7c9", "#fdc003", "#fcbe02", "#fcbf03"], tol=.05, within=tubes_within(668, 760),
                         grow=1, paint="#ffcf5a", glow=("#ff9a2a", 9, 1.6)),
        "tube_hi": dict(colours=["#f4e7c9", "#fdc003", "#fcbe02", "#fcbf03"], tol=.05, within=tubes_within(560, 668),
                        grow=1, paint="#ffe07a", glow=("#ffb03a", 9, 1.6)),
        "grille": dict(colours=["#fde5ac", "#fde4ab"], tol=.04, within=[(330, 660), (600, 660), (600, 890), (330, 890)],
                       grow=1, paint="#fff0b0", glow=("#ffc04a", 10, 1.2)),
    }
    lights = {"rays": dict(file="rays_blue", size=13.4, at=(512, 520)),
              "glow": dict(file="glow_blue", size=12.5, at=(512, 480)),
              "halo": dict(file="glow_pink", size=10.0, at=(512, 330))}
    tier = "bonus"
    GRILLE = U(465, 780)
    TUBE_X = (U(180, 0)[0], U(760, 0)[0])

    def rest(self):
        """the jukebox is on: neon, arch and tubes lit, the grille warm, a blue glow and faint rays behind"""
        return {"ov": {"neon": 1.0, "arch": .85, "arch2": .85, "tube_lo": 1.0, "tube_mid": 1.0, "tube_hi": 1.0,
                       "grille": .5},
                "lt": {"glow": {"a": .55}, "halo": {"a": .35}, "rays": {"a": .4}}}

    @staticmethod
    def fill(step, lo=.15):
        return {"tube_lo": 1.0 if step >= 1 else lo, "tube_mid": 1.0 if step >= 2 else lo,
                "tube_hi": 1.0 if step >= 3 else lo}

    def idle(self, f, n):
        t = f / n
        b = decay(f % 18, 0, .35)
        fl = {50: .3, 51: .95, 52: .4}.get(f, .95)
        ov = dict(self.fill((f // 6) % 4), neon=fl, arch=.75 + .2 * wave(t, 4), arch2=.75 - .2 * wave(t, 4),
                  grille=.35 + .5 * b)
        return {"base": dict(sz=1 - .025 * b, sx=1 + .012 * b), "b": {"top": dict(z=.06 * b)}, "ov": ov,
                "lt": {"rays": dict(a=.55 + .1 * wave(t, 4), r=360 / 14 * t), "glow": dict(a=.62 + .15 * wave(t, 2), s=1 + .04 * wave(t, 2)),
                       "halo": dict(a=.35 + .1 * wave(t, 2, .25))}}

    def land(self, f, n):
        k = decay(f, 0, .2)
        ov = {"tube_lo": .3 + .7 * k, "tube_mid": .3 + .7 * k, "tube_hi": .3 + .7 * k, "neon": 1.0, "arch": .8 + .2 * k,
              "arch2": .8 + .2 * k, "grille": .4 + .6 * k}
        return {"base": squash_land(f, 1.1),
                "b": {"top": dict(z=max(0, spring(f, 0, .25, 10, .3))),
                      "xfs": dict(sx=1 + spring(f, 0, .08, 8, .3), sy=1 + spring(f, 0, .08, 8, .3))},
                "ov": ov,
                "lt": {"rays": dict(a=.9 - .5 * f / 12, s=.7 + .4 * ease_out(f / 12)),
                       "glow": dict(a=.5 + .5 * k, s=1.2 - .2 * f / 12), "halo": dict(a=.5)}}

    def hit(self, f, n):
        beat = decay(f % 8, 0, .35)
        big = sum(spring(f, x, .1, 8, .3) for x in (8, 24, 40))
        e = win(f, 2, 44)
        ov = dict(self.fill((f // 3) % 4), neon=.55 + .45 * (1 - beat) if f % 8 == 0 else 1.0,
                  arch=1.0 if (f // 8) % 2 == 0 else .55, arch2=.55 if (f // 8) % 2 == 0 else 1.0, grille=.5 + .5 * beat)
        return {"base": dict(sz=1 - .04 * beat * e, sx=1 + .02 * beat * e),
                "mid": dict(sx=1 + .04 * e, sz=1 + .04 * e),
                "b": {"top": dict(z=.1 * beat * e, r=4 * math.sin(f * .4) * e), "xfs": dict(sx=1 + big, sy=1 + big)},
                "ov": ov,
                "lt": {"rays": dict(a=.9 * e + .1, r=120 * f / 46, s=1.05 + .08 * beat),
                       "glow": dict(a=.75 + .25 * beat, s=1.1), "halo": dict(a=.6 + .3 * beat)}}

    NEON_ON = {13: 1, 14: 0, 15: 1, 16: .3, 17: 0, 18: 1}

    def appear(self, f, n):
        g = max(.04, back_out(clamp(f / 10)))
        neon = 0.0 if f < 13 else self.NEON_ON.get(f, 1.0)
        ov = {"tube_lo": clamp((f - 6) / 2), "tube_mid": clamp((f - 9) / 2), "tube_hi": clamp((f - 12) / 2),
              "arch": clamp((f - 12) / 2), "arch2": clamp((f - 13) / 2), "grille": clamp((f - 14) / 3) * .6,
              "neon": neon, "neon_off": 1.0 - neon}
        ramp = clamp((f - 14) / 10)
        return {"mid": dict(sx=g, sz=g), "b": {"top": dict(z=max(0, spring(f, 10, .25, 10, .3)))}, "ov": ov,
                "lt": {"rays": dict(a=.5 * ramp, s=.6 + .4 * ramp), "glow": dict(a=.6 * ramp), "halo": dict(a=.3 * ramp)}}

    def bubbles(self, rng, f0s, f_end):
        out = []
        for i, f0 in enumerate(f0s):
            x = self.TUBE_X[i % 2] + rng.uniform(-.15, .15)
            z0, z1 = U(0, 880)[1], U(0, 590)[1]
            f1 = min(f_end, f0 + 26)
            out.append(dict(kind="bubble", f0=f0, f1=f1, front=True,
                            path=(lambda x, z0, z1, ph: lambda t: (x + .12 * math.sin(t * 9 + ph), z0 + (z1 - z0) * t,
                                                                    .35 + .1 * t, 0.0, clamp(t / .1) * clamp((1 - t) / .2)))
                            (x, z0, z1, rng.uniform(0, 6))))
        return out

    def fx(self, clip, rng):
        gx, gz = self.GRILLE
        if clip == "hit":
            out = []
            for i in range(9):
                f0 = 4 + i * 4
                out.append(dict(kind=["note", "note2", "note_gold"][i % 3], f0=f0, f1=min(46, f0 + 20), front=True,
                                path=rise(gx + rng.uniform(-.5, .5), gz, rng.uniform(-3, 3), rng.uniform(2.5, 4),
                                          .8, 1.3, .3, rng.uniform(0, 6))))
            out += burst(rng, ["confetti_blue", "confetti_pink", "star"], 10, 0, 1.5, 8, 40, (4, 8), 3.0, (1.0, .7),
                         -10.0, (math.pi * .05, math.pi * .95), 2.0)
            return out + self.bubbles(rng, range(2, 40, 5), 46)
        if clip == "land":
            return burst(rng, ["twinkle", "star"], 5, 0, 1.0, 0, 12, (4, 7), 1.0, (.8, .4), -6.0, (0, 2 * math.pi), 3.5)
        if clip == "appear":
            return burst(rng, ["twinkle", "twinkle_gold"], 6, 0, 0, 17, 24, (4, 7), 1.0, (.8, .4), -6.0,
                         (0, 2 * math.pi), 3.5) + self.bubbles(rng, (8, 12), 24)
        if clip == "idle":
            return self.bubbles(rng, (2, 11, 20, 29, 38), 70)
        return []
