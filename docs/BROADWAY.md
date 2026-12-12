# Broadway on Nashville - design spec (2026-11-22)

A Stake Engine slot built from Power Outage (`zeqpz/poweroutage`, e9f5c03 - the iOS-fixed build that is live) with
the `zeqpz/workflow` skills and agents. Same engine: 5x5 cluster pays, tumbles, cell Multis, FS / XFS scatters,
Bonus Boost, RTP 96.7%, max 10,000x. New: the theme, every picture, every animation (Blender), every sound except the
HUD buttons, the music, the Multis' look, and one new mechanic - **Encore**.

**Kept exactly as they are (owner):** the HUD, the bonus buy menu (its layout and behaviour; its banner pictures are
re-themed), and the black-and-white SMUKIEZ introduction.

## Look

Flat adult-animation sitcom cartoon - the drawing style of shows like Rick and Morty / Family Guy: thick clean black
outlines, flat colour, one hard cel shade, big expressive eyes, chunky simple shapes. **Original characters only** -
no characters from those shows, no real people, no real bars, brands or signs (the owner's reference photo is a real
bar's neon sign: we take the idea - a neon cowgirl with a guitar - not its name or design).

Palette: neon hot pink, neon electric blue, neon red, marquee-bulb amber/gold, warm honky-tonk wood, deep navy night.

## No character beside the board

(Owner, 2026-11-24: "get rid of the character".) The game was first built with a cowgirl guitarist, Rosie, as a live 2D rig
left of the board with reaction clips. She is out of the game: no rig, no phone stills, no reactions, and no mention in
the cards or rules. The bar's empty stage shows where she stood; the Encore card shows a red guitar in a spotlight
(`tools/broadway/gen_encore_icon.py`). Her pipeline and source art stay in the repo, unused.

## Symbols (ids unchanged)

| id | symbol |
|---|---|
| H1 | The Crooner - an original pompadoured country star in a rhinestone suit singing into a vintage mic |
| H2 | The Bachelorette - a bride-to-be in a pink cowboy hat and veil, mid "woo!" |
| H3 | The Fiddler - a bearded old-timer sawing a fiddle |
| H4 | Mechanical Bull - bucking, with a comic face |
| H5 | Hot Chicken - fiery red Nashville hot chicken on white bread with pickles, flames |
| H6 | Rhinestone Boot - a red cowboy boot with a gold star and spur |
| H7 | Banjo |
| L1 | Lucky Horseshoe |
| L3 | Guitar Pick |
| L4 | Harmonica |
| M | **Gold Record** Multi - a spinning record whose disc shows its value's certification: black vinyl (low), silver, gold, platinum, diamond (x500+) |
| BS | "FS" in neon tube letters on a marquee star with chasing bulbs |
| ES | "XFS" in neon over a glowing retro jukebox |

Feature names: Multi = **Gold Record**; Wall Line = **Hit Parade** (a run of records); Full Wall = **Sold-Out Show**;
line drops = **Tips** (the small multipliers a paid cluster leaves). Standard Bonus / Xtreme Bonus keep their names.
Multi numerals: neon-tube figures coloured by value (glow baked into the glyph art, so phones need no filters).

## Encore (the new mechanic)

When a spin's tumbles are over and the board pays nothing more, the crowd can call an **Encore**: a stage spotlight
sweeps the board and locks onto a premium symbol (the Headliner, H1-H7), and **every copy of one regular symbol
(L1 / L3 / L4) on the board turns into the Headliner**, and that always makes a paying cluster of it. Then the board is
paid again and the tumbles carry on as normal (Gold Records go off, cell multipliers count). At most one Encore per spin (per free spin in a bonus). It can
come on any spin, losing or winning, more often in the bonus.

Math (`math-sdk/games/broadway_5x5`): after `settle_boosters`, if no wincap, roll `encore_chance_*` (base / free /
extreme); then among every (source, target) pair - source a low on the board with >= 3 copies, target a premium -
keep only those whose swap makes a cluster of the target big enough to pay (`encore_pays`), and draw one weighted by
the source's count x the target's `encore_target_weights`. No such pair, no Encore. (Owner, 2026-12-11: "make sure the
encore is actually in the math and gives wins by creating lines / wins" - before, the source and target were drawn
blind and about 4 Encores in 5 changed the board and paid nothing; on the test sims now 100% pay. Since every one
pays, the odds came down - base 1/18 -> 1/90, standard free spins 1/6 -> 1/32, Xtreme 1/5 -> 1/32 - so the Encore's
share of the return stays where it was: a paying Encore about as often as before, and no empty ones.) Event, positions padded +1 like every other event:

```
{"type": "encore", "from": "L1", "to": "H3", "positions": [{"reel": r, "row": c}, ...]}
```

emitted after that cascade's final `setWin`/`setTotalWin`, before the follow-up cascade's events (`winInfo`,
`tumbleBoard`, `booster`, ...). The follow-up cascade has its own small tumble budget.

Frontend: a guitar riff, a spotlight sweeps and lands, ENCORE! title in neon, each `from` cell flips to `to` with
a neon flash (positions in the event), riff + crowd cheer. Phones: no spotlight canvas (a still cone image), no filters.

## Background and layout

(2026-11-23, owner: "make the background inside a nashville bar ... not static, small visual animations / details, no
people"; later the same day: "more appealing, more detailed and less bland" - the v2 painting, `art/broadway-src/bg4/`.)
The inside of an empty honky-tonk on Lower Broadway at night, seen straight on toward its back wall, in three clear
zones so it reads rich but not chaotic: **the stage** on the left (teal backdrop with gold stars, red curtains, a riser
with footlights, a drum kit, an amp stack, a mic and two coloured stage lamps - empty); **the
brick wall** in the middle (gold records, hanging guitars); **the bar** on the right (a carved back-bar with two teal
back-lit bottle shelves, taps, a coffee pot, red stools, a cowhide rug, a jukebox). The floor is dark polished wood that
mirrors the neon, with an inlaid star. Five neon signs (LIVE MUSIC, a pink guitar, HONKY TONK, a red boot, BAR) and one
string of party bulbs. The style allows painted lighting (glow, pools of colour, reflections) on top of the clean line
art. No people anywhere.
It is never still (`frontend/bgscene.js`, desktop only): each neon sign flickers on its own, the party bulbs and the
footlights chase, two stage-light beams (pink, blue) sway and swell, two ceiling fans turn, dust drifts through the
stage light, glints twinkle on the bottles, steam curls off the coffee pot, the jukebox's tubes run through the colours
and a shine sweeps the gold records. Phones show a still picture.
Xtreme Bonus: its own rooftop stage over the skyline with a fireworks show (simulated, see below). Board frame: a honky-tonk stage frame (wood,
brass, marquee bulbs, neon trim). Title logo: BROADWAY ON NASHVILLE in neon, right of the board (centred over it on a phone).

## v3 rework (2026-12-07): one light, live symbols, the guitar-string win line

(Owner: "symbols are too static as well as the background ... follow the new workflow ... animations that land, break,
and appear unique to the symbol ... FS and XFS ... draw attention ... including a glow ... less like AI and more human
made art ... follow all the lighting instructions"; "redo the win line coloring and the electric fx".)

- **One lighting rig** for everything: `art/scene_map.yaml` -> `art/lighting/rig.json` -> Blender node group `BWRig`.
  Key from the upper left (the stage lamps), cool violet cel shadow with a painted edge, a teal rim from the bar's
  back shelf, occluded to true outer edges. Diagram `art/scene_map.svg`.
- **Symbols** are rigged 2D (weights, rigid pieces such as the fiddle bow, the boot's rowel and the hot chicken's
  flames, overlays for neon/bulbs/tubes, light sprites, drawn particles in `art/fx3`) and lit by that rig:
  `tools/broadway/v3/` (prep3 -> normals -> symrig3 -> sheet3 -> pack3 -> make_phone_sheets). Clips per symbol:
  idle, land, hit, appear (the Encore flip plays it), and the Gold Record's multi. Every clip starts and ends on the
  rest pose. Clip matrix and symbol specs: `contracts/clips.json`, `contracts/symbols.json` (generated by
  `contracts3.py`). FS and XFS are never dark: their idle loops on the board at full speed (bulb chase, neon buzz,
  turning rays, breathing glow; the jukebox's tubes and bubbles).
- **The break**: a paid tile strains, tears into ink-edged pieces and throws its own drawn bits (`BREAK_BITS`,
  `assets/fx3`) in a flash of its own colour. The Power Outage electric short (white-hot buzz, yellow orb, cyan ring)
  and the voodoo dissolve kits are gone.
- **Win line**: a plucked guitar string (`frontend/winstring.js`): a glint lays a gold-wound string along the cluster,
  each pin lights, the string rings and settles; premiums bronze-gold, lows nickel. Cyan glows became marquee gold.
- **Room**: the bar painting flattened into painted flat areas with ink lines (`bg_flatten.py`), relit by the rig
  (`bg_relight.py`), composed into a plate plus 25 runtime light layers (`bg_compose.py`; `frontend/bgscene.js`:
  neon hum and stutter, bulb and footlight chases, stage beams, haze, jukebox colours, fans, glints, dust). The
  section below describes the v2 painting this was made from.
- **First-time GPU costs paid ahead** (frame times, `qa/v3/REPORT.md` section 6): `warmDraw()` uploads each burst kit
  in the idle slot that cuts it; `warmWinShow()` rehearses the win light show and the Multi values at 1% opacity
  while the features screen (or a replay's loading card) waits, so the first win does not freeze compiling shaders;
  the Multi values pop in on scale and opacity only (no animated blur/brightness - a render pass per value per frame).
- Phone sheets: `uv run --no-project --with pillow --with numpy python -I tools/broadway/make_phone_sheets.py`
  (the fallslotsga venv the script's docstring names is gone).
- QA: `qa/v3/REPORT.md`; `tools/broadway/qa_break.js [phone]` films every symbol's break from the burst canvas.
- **Xtreme fireworks (2026-12-08)** (owner: "make them realistic and simulated like real firework explosions"): the
  flat SVG bursts are gone. `tools/broadway/v3/fireworks/`:
  - `fw_plate.py` takes the three painted cartoon bursts out of `bonus_wall_xtreme.webp` (original kept in
    `art/fireworks/plate_painted.png`) and makes the sky matte and the river mask.
  - `fw_sim.py` simulates 27 aerial shells: a ballistic lift with a charcoal tail; stars thrown over a sphere; quadratic
    drag plus gravity; spark tails that cool from white-gold to red; and peony, chrysanthemum, willow, palm, crossette,
    strobe, ring, pistil, colour-change, crackle and glitter shells. It also does smoke lit by the bursts, motion
    blur, bloom, a hue-kept tone map and the river's rippled reflections, all behind the skyline. The output is a
    seamless 24 s loop of 720 frames (1920x1080, the plate's frame) in `art/fireworks/frames/` (gitignored).
    `--preview t1,t2` renders single times over the plate.
  - `fw_encode.py` (run in Blender) packs the frames into `assets/bg/xtreme_fireworks.webm` (VP9, 2.3 MB) and `.mp4`
    (H.264, 3.0 MB) with Blender's own FFmpeg, using the Standard view transform and no dither.
  - `fw_stills.py` makes the poster `xtreme_fireworks.webp` (frame 180) and both phone Xtreme plates. Landscape is the
    clean plate plus that frame. Portrait is its own painting with the bursts taken out and three shells simulated
    for it; the painted originals are in `art/fireworks/mobile_*_painted.png`.
  - Order: fw_plate -> fw_sim -> fw_encode -> fw_stills.
  - `bgscene.js` screens the video over the rooftop (`.bwroof .bwfwv`). It is fetched the first time the rooftop
    shows and plays only while it shows and the tab is visible. With reduced motion it is an `<img>` of the poster.
  - The desktop Xtreme intro card screens the poster over its wall. Phones get the stills only.
  - Shell positions: the right-hand shells break above or beside the logo sign. At 16:9 the window shows frame
    x 71-1849, y 40-1040; the sign covers x 1382-1704, y 184-429.

## Sound

Every sound effect re-made with Seed Audio (`tools/sfx/broadway_spec.py`) except the HUD buttons, which keep the base
build's sounds. New cues for Encore: `sfx_encore_riff`, `sfx_spotlight`, `sfx_flip`, `sfx_crowd_cheer`. Music: five
instrumental honky-tonk / country cues (Lyria 3 Pro, `tools/music/cues.py`).

## Ports

Mock RGS **8822**, launch config `broadway-game`.
