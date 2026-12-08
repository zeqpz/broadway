# Broadway on Nashville - art bible (v3, 2026-12-07)

The v3 rework follows the studio pipeline in `zeqpz/workflow` (`research/2d_base_tools_pipeline_2026-12-04.md`,
section 6.2): every graphic is built as stacked layers in one fixed order - **unlit original graphic -> inpaint and
edge pass -> shading layer -> lighting and atmosphere layers -> post** - on one scene map (`art/scene_map.yaml`)
and one lighting rig (`art/lighting/rig.json`). Shading and lighting are never painted into the art.

Why v3 (owner, 2026-12-07): "Symbols are too static as well as the background"; landings, breaks and appearances
unique to each symbol; FS and XFS must read as the bonus symbols, with a glow; the atmosphere should feel less like
AI and more like human-made art; follow the lighting instructions; the win line and the electric effects (left over
from Power Outage) replaced with something that fits the game.

## 1. Palette

`art/style_lock/palette.json`. Eight core inks with roles - ink `#1c1411`, honky navy `#1d2547`, barn red `#c3322a`,
**marquee gold `#f0b23a` (the win accent)**, **neon pink `#ff4fa0` (FS)**, **jukebox blue `#35b2ff` (XFS)**, tonk
wood `#94562c`, cream `#f4e7c9` - plus extended inks for skin, hair, food and metal. Every unlit base is snapped to
these inks region by region (no gradients survive). Shadow multiply `#7866a8`, rim `#57ebdb`.

## 2. Light direction and rim rule

Copied from `art/scene_map.yaml`: **key from the upper left** (the stage lamps; azimuth 135, elevation 35, 3200 K).
The cel shadow therefore falls on the **lower-right** of every form, in a cool violet (`rig.json` shadow), with a
painted, slightly wobbly edge - one shadow step, plus a small darker core deep in the turn. **Rim: a thin teal band
on right-facing edges** (the bar's back-shelf light). Ink takes no shade or rim. Practicals (neon, bulbs) glow; they
do not light the symbols. No asset may carry light from any other direction.

## 3. Line

Warm brush ink `#1c1411`. At the 1024 px master: outer silhouette 10-14 px, inner detail 4-7 px, tapering at the
ends, heavier on the shadow side. Never a uniform vector stroke, never a sticker outline round the whole symbol,
never a coloured outline. At 512 px: halve these.

## 4. Shape language per tier

| Tier | Symbols | Shapes |
|---|---|---|
| Bonus | FS (marquee star), XFS (jukebox) | the only symbols with their own light: neon letters, bulbs, glow and turning rays; biggest silhouettes, symmetrical, upright |
| High (characters) | H1 Crooner, H2 Bachelorette, H3 Fiddler | busts, faces big and readable, one prop each (mic, glow stick, fiddle), a strong head silhouette (pompadour, hat + veil, straw hat + beard) |
| High (objects) | H4 Bull, H5 Hot Chicken, H6 Boot, H7 Banjo | one chunky object each, a clear diagonal or upright silhouette |
| Multi | M Gold Record | a perfect disc; its tier colour is the only thing that changes |
| Low | L1 Horseshoe, L3 Pick, L4 Harmonica | simplest shapes, fewest lines, one main ink each (gold, red, steel/blue) |

Silhouette rule: at 64 px as black shapes, the tiers never get confused (Gate 5 check `qa/v3/gates.py silhouettes`).

## 5. Materials (as flat inks + the rig, never painted shine)

- Rhinestones, chrome, steel: a few flat cream/white chips in the base; the sparkle is an FX on the clip, not baked.
- Gold (records, horseshoe, bulbs): marquee gold base + gold dark ink for grooves; no gradient.
- Wood (fiddle, banjo): tonk wood flat, grain drawn as 2-3 ink strokes, not texture.
- Neon (FS, XFS, signs): the tube is a flat pale core; the glow is a LIGHT layer (6e), never in the base.
- Fabric: flat, with folds drawn in ink; the rig's cel shadow gives the form.
- Food (hot chicken): crust drawn as a lumpy ink silhouette with a few inner strokes; sauce flat red.

## 6. Typography

Display: the hand-built neon lettering of the logo sign (kept) and the FS / XFS neon letters (drawn as tubes, not a
font). UI: the HUD's own bundled face (kept, owner rule). No system fonts, no stock display fonts in new art.

## 7. Do / don't (the "generic AI" tells)

| Don't | Do |
|---|---|
| glossy plastic highlights, airbrush, gradients baked into a symbol | flat inks; the rig's cel shadow and rim do the form |
| light from different directions on different symbols | one key (upper left), one rim (right) for everything |
| glow borders / halos round every symbol | glow only on FS, XFS, neon and bulbs (practicals) |
| uniform vector outlines | brush ink with weight and taper |
| busy, evenly detailed everything | a few deliberate details per symbol; quiet areas |
| painted reflections and colour haze over the whole room | a flat room plate lit by separate, animated light layers |
| an electric bolt for the win line (Power Outage) | a plucked guitar string, gold for highs, nickel for lows |
| emoji, stock icons, stock fonts | hand-built lettering |

## 8. Characters / mascot

No mascot beside the board (owner, 2026-11-24). The three character symbols (H1-H3) are original people; no real
person, no character from any show. Expressions per clip are in `contracts/clips.json`.

## 9. Technical limits

- Masters: symbols 1024 px (all), backgrounds 3840x2160 (+ 2160x3840 phone crop).
- Symbol clips: Blender renders at 512 px over a 14-unit camera, packed to `frontend/assets/sym/d16|d24|d32` +
  phone `d8`; land <= 12 frames, hit 45-48, idle 60-72, appear 20-24 at 30 fps.
- Phones: no canvases beside the board's own, no CSS filters or blend modes, nothing animating at idle except the
  bonus symbols' baked loops; the background is a still plate (`slot-ios-webkit-memory`).
- Runtime light layers (background): opacity/transform only, additive via `mix-blend-mode: screen` on desktop only.
