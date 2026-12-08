"""Broadway v3: write the machine-checked specs the studio workflow asks for, FROM the rig specs (so they never drift):

  contracts/symbols.json   every symbol: tier, master size, its rig (bones, pieces, overlays, lights), what it breaks into
  contracts/clips.json     the clip matrix: each symbol's clips, frames, length, loop, the game moment that plays it,
                           and the one-line performance from its spec's docstring
  art/scene_map.svg        art/scene_map.yaml's light and layers as a simple diagram

  python tools/broadway/v3/contracts3.py
"""
import json, math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import rigs  # noqa: E402

TIER = {"H": "high", "L": "low", "M": "multiplier", "BS": "scatter (FS)", "ES": "scatter (XFS)"}
MOMENT = {
    "idle": "resting on the board: one cycle now and then on its own clock (BS/ES: always, full speed)",
    "land": "every tile's drop-in (reveal, skip, tumble refill); frame 0 is the rest pose every clip starts and ends on",
    "hit": "its cluster pays (winClipMs holds the moment until every tile has played through); then it breaks",
    "appear": "an Encore flip turns a symbol into this one (encoreShow)",
    "multi": "the Gold Record's Multi goes off (record and the boosted neighbours; neighbours play their hit)",
}
# mirrors BREAK_BITS in frontend/index.html (the torn pieces are cut at runtime from the flat icon)
BREAK_BITS = {
    "H1": ["rhinestone", "note", "note_gold"], "H2": ["confetti_pink", "star_pink", "confetti_blue", "confetti_gold"],
    "H3": ["hay", "note2", "string"], "H4": ["hay", "puff"], "H5": ["crumb", "sauce", "pickle", "crumb_bread", "flame"],
    "H6": ["rhinestone", "spark_gold", "star"], "H7": ["note", "string", "splinter", "note2"],
    "L1": ["spark_gold", "twinkle_gold"], "L3": ["note", "spark_gold"], "L4": ["note", "spring", "nut", "steam"],
    "M": ["spark_gold", "twinkle_gold", "note_gold"], "BS": ["star", "twinkle_gold", "confetti_pink"],
    "ES": ["bubble_blue", "note", "confetti_blue"],
}


def tier_of(sid):
    return TIER.get(sid) or TIER[sid[0]]


def rendered(n, clip):
    return n if clip == "idle" else n + 2 if clip == "land" else n + 1


def main():
    os.makedirs(os.path.join(ROOT, "contracts"), exist_ok=True)
    syms, clips = {}, {}
    for sid, sp in rigs.SPECS.items():
        doc = " ".join((type(sp).__doc__ or "").split())
        syms[sid] = {
            "class": type(sp).__name__, "tier": tier_of(sid), "master_px": 1024,
            "bones": {b: v.get("parent") for b, v in sp.bones.items()},
            "pieces": sorted(sp.pieces), "overlays": sorted(sp.overlays), "lights": sorted(sp.lights),
            "breaks_into": ["torn pieces (ink edges)"] + BREAK_BITS.get(sid, []),
            "performance": doc,
        }
        clips[sid] = {c: {"frames": rendered(n, c), "fps": rigs.FPS, "ms": round(rendered(n, c) / rigs.FPS * 1000),
                          "loop": c == "idle", "plays_on": MOMENT[c]} for c, n in sp.clips.items()}
    meta = {"generated_by": "tools/broadway/v3/contracts3.py from tools/broadway/v3/rigs.py + rigs_specs.py",
            "lighting": "art/lighting/rig.json (one rig: key upper left az 135 el 35, violet cel shadow, teal rim from the right)",
            "fallbacks": {"multi": "hit", "appear": "land"}}
    json.dump(dict(meta, symbols=syms), open(os.path.join(ROOT, "contracts", "symbols.json"), "w"), indent=2)
    json.dump(dict(meta, clips=clips), open(os.path.join(ROOT, "contracts", "clips.json"), "w"), indent=2)
    scene_svg()
    print(f"contracts: {len(syms)} symbols, {sum(len(c) for c in clips.values())} clips; art/scene_map.svg")


def scene_svg():
    """The scene map as a diagram: the 16:9 frame, the three zones of the room, the layer bands, the key and rim."""
    import yaml  # noqa: E402
    sm = yaml.safe_load(open(os.path.join(ROOT, "art", "scene_map.yaml"), encoding="utf-8"))
    W, H = 960, 540
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H + 190}" font-family="Segoe UI, sans-serif" font-size="13">',
           f'<rect width="{W}" height="{H + 190}" fill="#1c1626"/>',
           f'<rect x="0" y="0" width="{W}" height="{H}" fill="#2a2234" stroke="#8a7aa0"/>']
    for i, (name, col) in enumerate((("stage", "#33505a"), ("back wall (behind the board)", "#4a2f2a"), ("bar", "#3a3a30"))):
        out.append(f'<rect x="{i * W / 3:.0f}" y="0" width="{W / 3:.0f}" height="{H}" fill="{col}" opacity=".55"/>')
        out.append(f'<text x="{i * W / 3 + 10:.0f}" y="{H - 12}" fill="#d8cfe6">{name}</text>')
    # board
    out.append(f'<rect x="{W * .27:.0f}" y="{H * .06:.0f}" width="{W * .46:.0f}" height="{H * .88:.0f}" fill="none" stroke="#f0c040" stroke-width="3"/>')
    out.append(f'<rect x="{W * .3:.0f}" y="{H * .1:.0f}" width="{W * .4:.0f}" height="{H * .8:.0f}" fill="#141c3c"/>')
    for k, line in enumerate(("board: symbols", "key upper left, cel shadow lower right,", "teal rim on the right edge")):
        out.append(f'<text x="{W * .5:.0f}" y="{H * .5 + k * 18:.0f}" fill="#d8cfe6" text-anchor="middle">{line}</text>')
    # key light arrow from the upper left
    key, rim = sm["light"]["key"], sm["light"]["rim"]
    a = math.radians(key["azimuth_deg"])
    x0, y0 = W * .5 + math.cos(a) * 420, H * .5 - math.sin(a) * 420
    out.append('<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">'
               '<path d="M0 0L10 5L0 10z" fill="#ffd27a"/></marker>'
               '<marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto">'
               '<path d="M0 0L10 5L0 10z" fill="#57ebdb"/></marker></defs>')
    out.append(f'<line x1="{max(20, x0):.0f}" y1="{max(34, y0):.0f}" x2="{W * .33:.0f}" y2="{H * .2:.0f}" stroke="#ffd27a" stroke-width="4" marker-end="url(#ah)"/>')
    out.append(f'<text x="24" y="20" fill="#ffd27a">KEY: {key["source"]} - az {key["azimuth_deg"]}, el {key["elevation_deg"]}, {key["colour_temp_k"]} K</text>')
    out.append(f'<line x1="{W - 20}" y1="{H * .45:.0f}" x2="{W * .72:.0f}" y2="{H * .5:.0f}" stroke="#57ebdb" stroke-width="4" marker-end="url(#ar)"/>')
    src = rim["source"].split(", ", 1)
    for k, line in enumerate(["RIM: " + src[0] + ("," if len(src) > 1 else "")] + src[1:] +
                             [f'az {rim["azimuth_deg"]}, el {rim["elevation_deg"]}, {rim["colour_temp_k"]} K']):
        out.append(f'<text x="{W - 12}" y="{H * .3 + k * 18:.0f}" fill="#57ebdb" text-anchor="end">{line}</text>')
    # layer list under the frame
    y = H + 24
    out.append(f'<text x="12" y="{y}" fill="#ffffff" font-weight="bold">layers, back to front (band = share of the frame height)</text>')
    for i, l in enumerate(sm.get("layers", [])):
        what = re.sub(r"[<>&]", "", l["what"])
        txt = f'{l["id"]} [{l["band"][0]:.2f}-{l["band"][1]:.2f}]: {what if len(what) <= 118 else what[:115] + "..."}'
        out.append(f'<text x="12" y="{y + 22 + i * 18}" fill="#d8cfe6">{txt}</text>')
    shadow = sm["light"]["shadow"]["rgb"]
    out.append(f'<rect x="{W - 150}" y="{H + 10}" width="22" height="22" fill="rgb({",".join(str(round(c * 255)) for c in shadow)})"/>'
               f'<text x="{W - 122}" y="{H + 26}" fill="#d8cfe6">violet cel shadow</text>')
    out.append('</svg>')
    open(os.path.join(ROOT, "art", "scene_map.svg"), "w", encoding="utf-8").write("\n".join(out))


if __name__ == "__main__":
    main()
