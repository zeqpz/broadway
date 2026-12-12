"""Broadway on Nashville, polish pass (2026-12-11): the three feature cards on the intro screen, the Multi numerals and
the ring behind them, all painted through OpenRouter in the game's honky-tonk style.

  card_gold    the Gold Record card: a walnut sign board with marquee bulbs and a brass title plate
  card_encore  the Encore card: a red velvet stage curtain with a fringed valance and footlights
  card_fs      the Free Spins card: a jukebox front with pink and blue neon round its arch
  vnum         the Multi numerals as Western wood type (x 0-9 .), one flat gold fill so vnum_ink.py can recolour them
  vborder      the ring behind a Multi value: a walnut marquee ring with amber bulbs

Each card keeps a blank title plate and a blank cream panel: the page writes its own (translated) title, icon and text.
usage: python tools/broadway/gen_polish_bw.py gen [name,..]   (OpenRouter, the raw pictures in art/broadway-src/ui/)
       python tools/broadway/gen_polish_bw.py lights          (the cards' bulbs and neon as layers: feature_fx/)
       python tools/broadway/gen_polish_bw.py fit             (the cards into frontend/assets/; their phone copies:
                                                               make_mobile_art.py feature_gold.webp ...)
The numerals and the ring then go through tools/broadway/vnum.py and vnum_ink.py."""
import os, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import orimg

ROOT = orimg.ROOT
SRC = os.path.join(ROOT, "art", "broadway-src")
RAW = os.path.join(SRC, "ui")
ASSETS = os.path.join(ROOT, "frontend", "assets")
MODEL = "openai/gpt-image-2.6-sunburst"
REF = lambda s: os.path.join(SRC, s + "_v1.png")

STYLE = ("Art style: an American adult-animation TV cartoon crossed with a premium casual slot game UI - clean uniform thick "
         "BLACK outlines, FLAT solid colours with one hard-edged darker shade per colour, small simple white highlights on "
         "shiny parts, chunky readable shapes with rich cartoon detail, no gradients, no glow haze, no realistic lighting, "
         "crisp clean vector cartoon. Palette (Lower Broadway, Nashville, at night): night navy #12163A, deep indigo #241E5C, "
         "neon hot pink #FF3FA4, neon electric blue #2FA8FF, neon red #FF3B3B, marquee amber #FFC23A, gold #E8B23A, "
         "rhinestone white #F7F4FF, honky-tonk wood #8A5A33, dark walnut #4A2C18, brass #C9A040, boot red #C8282E, "
         "cream #F4E7C9, black #111111. Original design: no logos, no brands, no real business names, no characters from "
         "any existing show or game. Transparent background.")
REFNOTE = ("The attached pictures are symbols from this same game: match their outline weight, flat colouring and level of "
           "detail exactly - but do not draw them.")
CARD = ("A tall portrait cartoon INFO CARD for a slot game's feature screen, seen perfectly straight on, symmetrical left to "
        "right, the card filling the whole picture from top to bottom. Layout, keep it exactly: across the top a wide "
        "horizontal TITLE PLATE about one eighth of the card's height, left COMPLETELY BLANK with no letters on it; below it "
        "one big rectangular CONTENT PANEL filling the rest of the card - a flat plain light cream (#F4E7C9) paper poster "
        "panel with a thin darker cream inner border, COMPLETELY EMPTY: no pictures, no letters, no pattern, no stains, "
        "because the game writes its own text and picture on it. Nothing written anywhere on the card. ")
WOOD = ("chunky cartoon polished dark-walnut wood planks with brass corner plates and round brass studs, a thick black "
        "outline, flat wood colour with one hard darker shade and a few simple grain lines")
BULBS = "round glowing amber marquee light bulbs set evenly along it, each bulb a flat bright circle with a white highlight"

JOBS = {   # name: (prompt, aspect, refs)
    "card_gold": (CARD + "The card's frame: a honky-tonk SIGN BOARD of " + WOOD + ", with " + BULBS + " running down the "
                  "left and right sides of the frame; the title plate a polished gold-brass plate (#E8B23A, a hard darker "
                  "gold shade on its lower edge, two round rivets, a thick black outline) across the top of the frame; a "
                  "small flat gold star on each brass corner plate.", "3:4", ["H1", "M"]),
    "card_encore": (CARD + "The card's frame: a theatre STAGE opening - deep red velvet curtains (#C8282E with one hard darker "
                    "red shade in the folds, gold rope tie-backs) gathered down the left and right sides of the card, a "
                    "scalloped red velvet valance with gold fringe across the top that holds the title plate (a plain flat "
                    "dark red band, #8A1F1F, edged in gold), and along the bottom edge a strip of dark walnut stage floor "
                    "with a row of small amber footlight bulbs. The curtains frame the cream panel but do not cover it.",
                    "3:4", ["H1", "H5"]),
    "card_fs": (CARD + "The card's frame: a vintage cartoon JUKEBOX front - a rounded arched top of polished walnut wood and "
                "chrome, with two glowing neon tubes running round the arch and down both sides: a hot-pink tube (#FF3FA4) "
                "on the outside and an electric-blue tube (#2FA8FF) inside it, each tube a flat colour with a thin white "
                "core line and a black outline; the title plate a chrome-edged dark navy (#12163A) glass strip across the "
                "top inside the arch; a row of chrome grille bars along the bottom edge below the cream panel.",
                "3:4", ["BS", "ES"]),
    "vnum": ('A 4 by 3 grid of separate game glyphs on a transparent background, one glyph centred in each cell with plenty '
             'of empty space round it, nothing touching: row 1 "x 0 1 2", row 2 "3 4 5 6", row 3 "7 8 9 ." (a '
             'multiplication x, the ten digits and a full stop) - chunky WESTERN WOOD-TYPE numerals like the big numbers '
             'on an old Nashville honky-tonk show bill or rodeo poster: bold Tuscan-style slab shapes with small forked '
             'spur serifs and a slightly pinched waist, each glyph ONE flat bright marquee-gold fill (#FFC23A), one hard '
             'darker amber-brown shade (#B8791F) on the lower right side of every stroke, a thin white inline highlight '
             'running down the middle of each thick stroke, and a thick even black outline round the whole glyph. All '
             'twelve glyphs the same height, weight and style, very readable at a small size, no drop shadow, nothing '
             'behind them.', "1:1", ["H1"]),
    "vborder": ("A single round MARQUEE RING seen straight on, a perfect circle centred in the picture and filling it: a "
                "chunky ring of polished dark-walnut wood (#4A2C18, one hard darker shade, a few grain lines) with a thin "
                "gold-brass rim (#E8B23A) on its inner and outer edges, twelve small round glowing amber marquee bulbs "
                "(#FFC23A, each a flat circle with a tiny white highlight) set evenly round it, a thick black outline. The "
                "ring band is fairly thin, about one ninth of the circle's diameter, and the whole middle inside the ring "
                "is COMPLETELY EMPTY and TRANSPARENT. Nothing else.", "1:1", ["H1"]),
}
CARDS = ("card_gold", "card_encore", "card_fs")


def gen(name):
    prompt, aspect, refs = JOBS[name]
    out = os.path.join(RAW, name + ".png")
    full = prompt + " " + STYLE + " " + REFNOTE
    try:
        _, cost = orimg.generate(out, full, aspect, True, [REF(r) for r in refs], MODEL, "high")
    except RuntimeError as e:
        return f"{name} FAIL {e}"
    return f"{name} ok ${cost}"


# the title plate's colour on each card (searched for in the top part of the card): gold brass, dark velvet red, navy glass
PLATE = {"card_gold": ((232, 178, 58), .3), "card_encore": ((138, 31, 31), .25), "card_fs": ((18, 22, 58), .4)}


def fill_panel(im):
    """The model leaves the middle of the cream panel see-through (it was told the picture's background is): every pixel
    of the panel inside its drawn border - the cream and the hole, one region round the card's middle - becomes the
    panel's own flat cream. Returns the picture and the panel's box."""
    import cv2
    a = np.asarray(im).astype(int)
    H, W = a.shape[:2]
    rgb, al = a[..., :3], a[..., 3]
    creamish = (al >= 250) & (np.abs(rgb - [243, 223, 185]).max(-1) < 26)
    _, lab = cv2.connectedComponents(((al < 250) | creamish).astype(np.uint8), connectivity=4)
    comp = lab == lab[int(H * .62), W // 2]
    ys, xs = np.nonzero(comp)
    assert xs.min() > 0 and ys.min() > 0 and xs.max() < W - 1 and ys.max() < H - 1, "the panel leaks into the background"
    a[comp, :3] = np.median(rgb[creamish & comp], axis=0)
    a[comp, 3] = 255
    return Image.fromarray(a.astype(np.uint8), "RGBA"), (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)


def plate_box(im, name):
    """The title plate: the biggest patch of its colour in the top of the card."""
    import cv2
    col, top = PLATE[name]
    a = np.asarray(im).astype(int)
    H = a.shape[0]
    m = ((a[..., 3] > 200) & (np.abs(a[..., :3] - col).max(-1) < 40)).astype(np.uint8)
    m[int(H * top):] = 0
    n, lab, st, _ = cv2.connectedComponentsWithStats(m, connectivity=4)
    k = 1 + int(np.argmax(st[1:, cv2.CC_STAT_AREA]))
    x, y, w, h = st[k, :4]
    return x, y, x + w, y + h


def fit():
    """Each card: its panel filled, trimmed to its painted edge and fitted to 3:4 (the page draws it 100% x 100%); the plate's and the panel's boxes (fractions of the card) for the stylesheet."""
    import json
    boxes = {}
    for name in CARDS:
        im = Image.open(os.path.join(RAW, name + ".png")).convert("RGBA")
        im, panel = fill_panel(im)
        plate = plate_box(im, name)
        a = np.asarray(im.getchannel("A"))
        ys, xs = np.nonzero(a > 24)
        x0, y0, x1, y1 = xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
        im = im.crop((x0, y0, x1, y1))
        fr = lambda b: [round((b[0] - x0) / (x1 - x0), 4), round((b[1] - y0) / (y1 - y0), 4),
                        round((b[2] - x0) / (x1 - x0), 4), round((b[3] - y0) / (y1 - y0), 4)]
        slug = name.replace("card_", "")
        boxes[slug] = {"panel": fr(panel), "plate": fr(plate)}
        im.resize((840, 1120), Image.LANCZOS).save(os.path.join(ASSETS, f"feature_{slug}.webp"), "WEBP", quality=90,
                                                    alpha_quality=100, method=6)
        print(name, "->", f"feature_{slug}.webp", im.size, boxes[slug])
    with open(os.path.join(RAW, "cards_layout.json"), "w") as fh:
        json.dump(boxes, fh, indent=1)


# ---------------------------------------------------------------------------------------------------------------- lights
# The cards' own lights, cut from their paintings (desktop only; phones and reduced motion keep the painting as it is):
#   gold / encore  the marquee bulbs and the footlights: an OFF layer (every bulb dimmed) over the painting and three
#                  layers of LIT bulbs (every third bulb round the frame, with a warm bloom) that take turns: a chase
#   fs             the jukebox's neon tubes: a GLOW layer (their bloom) that hums, and an OFF layer that flashes in
#                  for the odd stutter
# frontend/assets/feature_fx/<card>_<layer>.webp, at 2/3 of the card's size (the page stretches them over it).
FX = os.path.join(ASSETS, "feature_fx")
FXSIZE = (560, 747)


def bulbs(im, slug):
    """The bulbs on a card: round blobs of marquee amber with their white highlights (on the Encore card only the
    footlights along the stage floor - its tassels are amber too)."""
    import cv2
    a = np.asarray(im).astype(int)
    rgb, al = a[..., :3], a[..., 3]
    R, G, B = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    amber = (al > 200) & (R > 215) & (G > 150) & (G < 225) & (B < 120)
    hi = (al > 200) & (R > 235) & (G > 225) & (B > 200)
    m = cv2.morphologyEx((amber | hi).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(m, connectivity=8)
    H, W = m.shape
    out = []
    for k in range(1, n):
        x, y, w, h, area = st[k]
        if area < 120 or area > 2500 or not (.7 < w / h < 1.4) or area / (w * h) < .55:
            continue
        if slug == "encore" and y < H * .92:
            continue
        out.append((lab == k, cen[k]))
    # in order round the frame (clockwise from the top), or left to right along the footlights
    if slug == "encore":
        out.sort(key=lambda b: b[1][0])
    else:
        out.sort(key=lambda b: np.arctan2(b[1][1] - H / 2, b[1][0] - W / 2))
    return out


def layer(rgba, name):
    os.makedirs(FX, exist_ok=True)
    Image.fromarray(np.clip(rgba, 0, 255).astype(np.uint8), "RGBA").resize(FXSIZE, Image.LANCZOS).save(
        os.path.join(FX, name + ".webp"), "WEBP", quality=88, alpha_quality=90, method=6)


def lights():
    import cv2
    for slug in ("gold", "encore"):
        im = Image.open(os.path.join(ASSETS, f"feature_{slug}.webp")).convert("RGBA")
        a = np.asarray(im).astype(np.float32)
        bs = bulbs(im, slug)
        allm = np.zeros(a.shape[:2], bool)
        for m, _ in bs:
            allm |= m
        cover = cv2.dilate(allm.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
        off = np.zeros_like(a)
        grey = a[..., :3].mean(-1, keepdims=True)
        off[..., :3] = (a[..., :3] * .55 + grey * .15) * .62          # the bulb with its light out: a dull brass glass
        off[..., 3] = np.where(cover, a[..., 3], 0)
        layer(off, f"{slug}_off")
        d = max(8.0, float(np.sqrt(np.mean([m.sum() for m, _ in bs]))) * .55)
        for g, tag in enumerate("abc"):
            gm = np.zeros(a.shape[:2], bool)
            for i, (m, _) in enumerate(bs):
                if i % 3 == g:
                    gm |= m
            gc = cv2.dilate(gm.astype(np.uint8), np.ones((5, 5), np.uint8)) > 0
            bloom = cv2.GaussianBlur(gm.astype(np.float32), (0, 0), d) * .9
            lit = np.zeros_like(a)
            lit[..., 0], lit[..., 1], lit[..., 2] = 255, 214, 120                 # the bloom: warm bulb light
            lit[..., 3] = np.clip(bloom * 255 * 1.6, 0, 170)
            lit[gc, :3] = np.minimum(255, a[gc, :3] * 1.12 + 10)                 # the bulb itself, a touch hotter
            lit[gc, 3] = a[gc, 3]
            layer(lit, f"{slug}_{tag}")
        print(slug, len(bs), "bulbs")
    # the jukebox's neon: pink and blue tubes with their white cores
    im = Image.open(os.path.join(ASSETS, "feature_fs.webp")).convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    R, G, B, A = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    pink = (A > 200) & (R > 200) & (G < 140) & (B > 110)
    blue = (A > 200) & (B > 200) & (R < 140) & (G > 120)
    tube = cv2.morphologyEx((pink | blue).astype(np.uint8), cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8)) > 0
    core = (A > 200) & (R > 225) & (G > 225) & (B > 225) & (cv2.dilate(tube.astype(np.uint8), np.ones((9, 9), np.uint8)) > 0)
    tube |= core
    cover = cv2.dilate(tube.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    off = np.zeros_like(a)
    off[..., :3] = a[..., :3] * .38 + 18                                       # the glass tube unlit
    off[..., 3] = np.where(cover, A, 0)
    layer(off, "fs_off")
    col = np.where(tube[..., None], a[..., :3], 0)
    k = 14
    glow_rgb = cv2.GaussianBlur(col, (0, 0), k)
    glow_a = cv2.GaussianBlur(tube.astype(np.float32), (0, 0), k)
    glow = np.zeros_like(a)
    glow[..., :3] = glow_rgb / np.maximum(glow_a[..., None], 1e-4)
    glow[..., 3] = np.clip(glow_a * 255 * 1.5, 0, 150)
    layer(glow, "fs_glow")
    print("fs tubes", int(tube.sum()), "px")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gen"
    names = sys.argv[2].split(",") if len(sys.argv) > 2 else list(JOBS)
    if cmd == "gen":
        with ThreadPoolExecutor(5) as ex:
            for r in ex.map(gen, names):
                print(r, flush=True)
    elif cmd == "fit":
        fit()
    elif cmd == "lights":
        lights()
