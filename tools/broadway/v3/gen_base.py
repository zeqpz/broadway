"""Broadway v3, Gate 6b: the UNLIT original graphic of every symbol (art/sym_<ID>/gen_<n>.png).

The workflow's rule (zeqpz/workflow research/2d_base_tools_pipeline_2026-12-04.md 6.2): the image model paints flat,
unlit colour only - no shading, no shadows, no highlights, no rim light, no glow - because shading comes later from
the one lighting rig (art/lighting/rig.json) and light from separate layers. flatten.py then snaps every inked region
to one palette ink, which also removes any shading the model slips in.

Style lock: once a master is picked (art/style_lock/refs/*.png) every call sends it as a reference.

usage: python tools/broadway/v3/gen_base.py <ID,ID..|all> [--n 2] [--ref-old] [--tag a]
       --ref-old   also send the v2 symbol as a composition reference (form stays close to what the owner saw)
"""
import argparse, glob, json, os, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import orimg

ROOT = orimg.ROOT
ART = os.path.join(ROOT, "art")
REFS = os.path.join(ART, "style_lock", "refs")
PROV = os.path.join(ART, "provenance.jsonl")
MODEL = "openai/gpt-image-2.6-sunburst"

SUBJECT = {
    "H1": "THE CROONER, head and chest: an original cartoon country-music star - a huge white ten-gallon hat with a "
          "turquoise hatband, a thick brown horseshoe moustache, a cocky open-mouthed grin with one gold tooth, one "
          "eyebrow up, a white western suit with long fringe and a few embroidered red roses, a red shirt and a "
          "turquoise bolo tie. His right hand (screen left) holds a chrome vintage microphone up near his mouth, the "
          "arm clearly separate from the chest; his other hand points at the viewer.",
    "H2": "THE BACHELORETTE, head and chest: an original cartoon bride-to-be on a wild night out - big blonde hair, a "
          "pink cowboy hat with a short white veil hanging behind, a pink sash over a white top, eyes squeezed shut, "
          "mouth wide open in a happy 'woo!'. One arm is raised high (screen right), fist clenched round a pink glow "
          "stick, the arm clearly separate from the head.",
    "H3": "THE FIDDLER, head and chest: an original cartoon old-timer bluegrass fiddler - a long scraggly white beard, "
          "a battered straw hat, a red checked shirt and suspenders, eyes closed in bliss, a wooden fiddle tucked "
          "under his chin (screen left) and a long bow held across it in his other hand, the bow arm clearly "
          "separate from the body.",
    "H4": "a cartoon MECHANICAL BULL bucking up on its front legs: brown hide body, a red saddle, big cream horns, a "
          "funny angry face with flared nostrils, a thick chrome pole straight down under its belly to a round base. "
          "No steam puffs.",
    "H5": "a cartoon NASHVILLE HOT CHICKEN: a big lumpy fiery red-orange crispy fried chicken piece on a thick slice "
          "of white bread, three green pickle slices on top pinned with a toothpick, and three separate cartoon "
          "flame shapes rising above it (not touching each other). No heat lines, no drips.",
    "H6": "a single cartoon RHINESTONE COWBOY BOOT standing upright, toe to screen left: tall red leather with cream "
          "stitched swirls, a gold star on the shaft, a few rhinestone chips, a silver spur on the heel with a "
          "separate five-point star rowel.",
    "H7": "a cartoon BANJO leaning at a slight angle: a round cream drum head inside a steel rim with little "
          "brackets, a long dark wood neck with pearl dots and tuning pegs, five strings.",
    "L1": "a single chunky gold LUCKY HORSESHOE, open end up, with six nail holes - as simple as a sweet, almost "
          "no inner lines.",
    "L3": "a single chunky barn-red GUITAR PICK, a rounded triangle point down, a cream five-point star in the "
          "middle - as simple as a sweet.",
    "L4": "a single chunky HARMONICA seen at a slight angle: steel cover plates on a blue body, a row of square "
          "holes - as simple as a sweet.",
    "M":  "a GOLD RECORD, the multiplier symbol: a chunky gold vinyl disc seen face-on, three or four flat groove "
          "rings drawn in a darker gold ink, a big plain red centre label with a small spindle hole - the label big "
          "and empty enough for a number to sit over it.",
    "BS": "the BONUS scatter 'FS': a big gold five-point marquee STAR with round light bulbs evenly round its edge "
          "(bulbs drawn unlit: plain pale cream circles), and on the star's face the two letters F and S, fat and "
          "chunky, built from neon tubes drawn UNLIT (a pale pink tube with a thin white core line, black outline), "
          "the letters filling the middle of the star. Only the letters F and S, no other text.",
    "ES": "the EXTREME scatter 'XFS': a chunky retro JUKEBOX front with an arched top, chrome trim, a speaker grille, "
          "four upright bubble tubes on its front drawn UNLIT (plain pale tubes), and across the arch the three "
          "letters X F S, fat and chunky, built from neon tubes drawn UNLIT (a pale blue tube with a thin white core "
          "line, black outline). Only the letters X, F and S, no other text.",
}

BASE = ("One slot-game symbol, centred on a fully transparent background, filling about 86% of a square canvas, a "
        "bold readable silhouette. No border, no sticker outline, no drop shadow, no background, no frame, no text "
        "unless asked.")
STYLE = (
    "STYLE - hand-made 2D animation art, like a cel painted for a 1990s TV cartoon: the drawing inked by hand with a "
    "brush pen in warm black ink - confident lines that swell and taper, heavier on the outer silhouette, thin for "
    "inner detail, a little imperfect, never a uniform vector stroke - then filled with FLAT opaque paint. "
    "UNLIT ALBEDO ONLY: every shape is ONE flat colour. NO shading, NO shadows, NO cast shadows, NO highlights, NO "
    "shine, NO reflections, NO rim light, NO glow, NO gradients, NO texture, NO airbrush. Light and shadow are added "
    "later by a lighting artist, so the paint must stay completely flat. Folds, grooves and details are drawn as ink "
    "lines only. Few, deliberate details; simple chunky shapes with quiet areas. Limited honky-tonk palette: barn red, "
    "marquee gold, cream, denim blue, tonk wood brown, neon pink, jukebox blue. Original design: no logos, no brands, "
    "no real people, no characters from any show.")


def refs_for(sid, ref_old):
    out = sorted(glob.glob(os.path.join(REFS, "*.png")))[:4]
    if ref_old:
        old = os.path.join(ART, "broadway-src", f"{sid}_v2.png")
        if os.path.exists(old):
            out.append(old)
    return out


def one(job):
    sid, n, ref_old, tag = job
    d = os.path.join(ART, f"sym_{sid}")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, f"gen_{tag}{n}.png")
    refs = refs_for(sid, ref_old)
    note = ""
    if refs:
        note = ("\n\nThe attached images: " + ("the first one(s) are the STYLE reference - match their ink line and flat "
                "unlit paint exactly, but draw only the symbol described. " if any(REFS in r for r in refs) else "")
                + ("The last one is an older drawing of the same symbol: keep its pose and composition, but redraw it "
                   "completely in the style above, flat and unlit." if ref_old else ""))
    p = f"{BASE}\nThe symbol: {SUBJECT[sid]}\n\n{STYLE}{note}"
    try:
        _, c = orimg.generate(out, p, refs=refs, model=MODEL)
        with open(PROV, "a", encoding="utf-8") as fh:
            fh.write(json.dumps({"file": os.path.relpath(out, ROOT).replace("\\", "/"), "step": "6b", "model": MODEL,
                                 "prompt_sha": __import__("hashlib").sha1(p.encode()).hexdigest()[:12],
                                 "refs": [os.path.relpath(r, ROOT).replace("\\", "/") for r in refs],
                                 "licence": "OpenAI output, commercial use"}) + "\n")
        return f"OK {sid} {os.path.basename(out)} {c}"
    except RuntimeError as e:
        return f"FAIL {sid} {e}"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("ids")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--ref-old", action="store_true")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    ids = list(SUBJECT) if a.ids == "all" else a.ids.split(",")
    jobs = [(s, k, a.ref_old, a.tag) for s in ids for k in range(a.n)]
    with ThreadPoolExecutor(6) as ex:
        for r in ex.map(one, jobs):
            print(r, flush=True)
