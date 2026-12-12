// Broadway on Nashville v3 (2026-12-07): the honky-tonk behind the board, alive and calm (no people in it).
//
// The plate (assets/bonus_wall.webp) is the room built in the pipeline's layer order (tools/broadway/v3/): the UNLIT
// flat painting (bg_flatten.py) x its SHADE (bg_relight.py: Blender, the one rig - stage lamps upper left, violet
// shadow) + the bar's steady teal back-light. Every light that MOVES is its own additive layer here
// (assets/bg/scene.json, bg_compose.py), screened over the plate:
//   neon      five signs, each tube + bloom + the light it throws on the wall, and a soft sheen of its colour on the
//             floor boards; each hums, and now and then stutters (a few quick drop-outs) on its own clock; the red
//             boot is tired: it stutters more and sometimes dies for a moment before it catches; the sign behind the
//             board only hums (the middle of the room stays the quietest, darkest zone)
//   bulbs     the party bulbs under the ceiling chase in three groups; the footlights run the other way, slower
//   pools     the pink and the blue stage lamp each lay a pool of colour on the stage; it breathes slowly
//   beams     each lamp's beam in the haze sways round its lens; haze drifts through the light; dust floats up in it
//   jukebox   its tubes fade through amber, pink and blue
//   props     two ceiling fans turn, glints wink on the back-lit bottles, steam rises off the coffee pot, a shine
//             crosses the gold records now and then
//   Xtreme    the rooftop stage (its own painting): a fireworks show over the skyline, simulated shell by shell (drag,
//             gravity, spark tails, smoke, the river's reflections: tools/broadway/v3/fireworks/) and played as a 24 s
//             seamless video loop (assets/bg/xtreme_fireworks.webm, .mp4 for browsers without VP9) screened over the
//             plate; fetched the first time the rooftop shows, played only while it shows and the tab is visible;
//             reduced motion gets its still (xtreme_fireworks.webp)
//   WallFX.start()        the signs strike up one after another (game start)
//   WallFX.surge(k, ms)   a bonus trigger / big win: every sign and bulb blinks together, the stage lamps flare
// One ticker (requestAnimationFrame, capped at 30 Hz) owns every light's opacity; CSS keyframes move only transforms.
// Only opacity and transform change. Hidden tab: the ticker stops (rAF) and the CSS loops pause. Reduced motion: every
// light at rest, nothing moves. Phones never run this (index.html loads it only off the phone tier): they get the
// composited still plate (assets/mobile/bg_*.webp: the same room with every light at rest baked in).
(function () {
  "use strict";
  let started = false;
  // the page asks for WallFX.start() and .surge() whether or not the scene ever builds: there from the first line
  window.WallFX = Object.assign(window.WallFX || {}, { start() { started = true; }, surge() {} });
  const wall = document.getElementById("bgwall");
  if (!wall || window.MOBILE) return;
  const REDUCED = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const scene = document.createElement("div");
  scene.id = "bgscene";
  scene.setAttribute("aria-hidden", "true");
  wall.appendChild(scene);

  // ---- styles for the pieces drawn here (the plate itself and #bgscene's box are index.html's)
  // (a blended layer must not sit in a stacking context of its own below #bgscene, or it screens onto nothing:
  //  .bwroom has no z-index, opacity or transform)
  const css = document.createElement("style");
  css.textContent = `
  #bgscene .bwroom, #bgscene .bwroof { position: absolute; inset: 0; pointer-events: none; }
  #bgscene .bwroom > *, #bgscene .bwroom i, #bgscene .bwroom b { position: absolute; display: block; pointer-events: none; user-select: none; }
  #bgscene .bwroof { display: none; }
  #bgscene.xtreme .bwroof { display: block; }
  #bgscene.xtreme .bwroom { display: none; }
  #bgscene .bwl { mix-blend-mode: screen; opacity: 0; }
  #bgscene .bwbeam { mix-blend-mode: screen; opacity: 0; transform-origin: 50% 0; transform: rotate(var(--r));
    animation: bwsway var(--d, 9s) ease-in-out var(--o, 0s) infinite alternate; }
  @keyframes bwsway { from { transform: rotate(calc(var(--r) - var(--a, 4deg))); } to { transform: rotate(calc(var(--r) + var(--a, 4deg))); } }
  #bgscene .bwhaze { animation: bwdrift var(--d, 40s) ease-in-out var(--o, 0s) infinite alternate; }
  @keyframes bwdrift { from { transform: translate(calc(-1 * var(--dx, 2%)), var(--dy, 1%)) scale(1.04); } to { transform: translate(var(--dx, 2%), calc(-1 * var(--dy, 1%))) scale(1.04); } }
  #bgscene .bwmote { width: .2cqw; height: .2cqw; margin: -.1cqw; border-radius: 50%; background: #FFF1D6; opacity: 0; scale: var(--s, 1);
    animation: bwmote var(--d, 10s) linear var(--o, 0s) infinite; }
  @keyframes bwmote { 0% { transform: translate(0, 0); opacity: 0; } 18% { opacity: var(--a, .5); } 78% { opacity: var(--a, .5); }
    100% { transform: translate(var(--dx, 0), var(--dy, -4cqh)); opacity: 0; } }
  #bgscene .bwfan .bwf-disc { inset: 0; transform: scaleY(.2); }
  #bgscene .bwfan .bwf-spin { inset: 0; animation: bwfan var(--d, 3.6s) linear var(--o, 0s) infinite; }
  #bgscene .bwfan svg { display: block; width: 100%; height: 100%; overflow: visible; }
  @keyframes bwfan { to { transform: rotate(360deg); } }
  #bgscene .bwfan .bwf-rod { left: 48.7%; width: 2.6%; top: 22%; height: 27%; background: #2a1a1c; box-shadow: 0 0 0 2px #1c1411; }
  #bgscene .bwfan .bwf-hub { left: 41%; width: 18%; top: 46.5%; height: 8%; border-radius: 50%; background: #6d5140; box-shadow: 0 0 0 2.5px #1c1411; }
  #bgscene .bwfan .bwf-lamp { left: 46.4%; width: 7.2%; top: 53.4%; height: 4.6%; border-radius: 0 0 50% 50% / 0 0 100% 100%; background: #FFE6A8;
    box-shadow: 0 0 0 2px #1c1411; }
  #bgscene .bwfan .bwf-glow { left: 30%; width: 40%; top: 44%; height: 26%; border-radius: 50%; mix-blend-mode: screen; opacity: .55;
    background: radial-gradient(closest-side, rgba(255, 214, 140, .55), rgba(255, 190, 110, .18) 55%, rgba(255, 170, 80, 0)); }
  #bgscene .bwrec { border-radius: 50%; overflow: hidden; }
  #bgscene .bwrec b { top: -20%; bottom: -20%; left: 0; width: 30%; transform: translateX(-170%) skewX(-22deg);
    background: linear-gradient(to right, rgba(255, 246, 214, 0), rgba(255, 246, 214, .55), rgba(255, 246, 214, 0));
    animation: bwrec 11s ease-in-out var(--o, 0s) infinite; }
  @keyframes bwrec { 0%, 84% { transform: translateX(-170%) skewX(-22deg); } 97%, 100% { transform: translateX(440%) skewX(-22deg); } }
  #bgscene .bwglint { width: 1cqw; height: 1cqw; margin: -.5cqw; opacity: 0; animation: bwglint var(--d, 6s) ease-in-out var(--o, 0s) infinite; }
  #bgscene .bwglint svg { display: block; width: 100%; height: 100%; }
  @keyframes bwglint { 0%, 70% { transform: scale(0) rotate(0deg); opacity: 0; } 81% { transform: scale(1) rotate(30deg); opacity: .95; }
    92%, 100% { transform: scale(0) rotate(60deg); opacity: 0; } }
  #bgscene .bwsteam { width: .9cqw; height: 4.4cqh; margin: -4.4cqh 0 0 -.45cqw; opacity: 0; transform-origin: 50% 100%;
    animation: bwsteam var(--d, 3s) ease-out var(--o, 0s) infinite; }
  #bgscene .bwsteam svg { display: block; width: 100%; height: 100%; }
  @keyframes bwsteam { 0% { transform: translateY(18%) scale(calc(.6 * var(--k, 1)), .5); opacity: 0; } 25% { opacity: .5; }
    100% { transform: translateY(-62%) scale(calc(1.25 * var(--k, 1)), 1.15); opacity: 0; } }
  /* the fireworks loop: its frame IS the plate's (16:9, the same box), black where nothing burns, so screen adds only light */
  #bgscene .bwroof .bwfwv { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: fill; display: block;
    mix-blend-mode: screen; pointer-events: none; user-select: none; opacity: 0; transition: opacity 1.2s ease; }
  #bgscene .bwroof .bwfwv.on { opacity: 1; }
  #bgscene.bwpause *, #bgscene.still * { animation-play-state: paused !important; }
  #bgscene.still .bwmote, #bgscene.still .bwglint, #bgscene.still .bwsteam { display: none; }
  `;
  document.head.appendChild(css);

  let seed = 1997;                                     // (fixed: the room behaves the same every visit)
  const rnd = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646;
  const rr = (a, b) => a + (b - a) * rnd();
  const pct = v => (v * 100).toFixed(3) + "%";
  // the rooftop shows in both bonuses (owner, 2026-12-11): body.roof (index.html sets it under the intro's black)
  const xtreme = () => document.body.classList.contains("roof");
  const AR = 16 / 9;   // the scene's box: a share of its width is this many times that share of its height

  // a ceiling fan seen from below, in the room's shadow (flat paint, brush-ink outline): four paddles on brass arms
  const BLADE = `<g><rect x="10" y="-4.5" width="22" height="9" fill="#6d5140" stroke="#1c1411" stroke-width="3"/>` +
    `<rect x="26" y="-14" width="70" height="28" rx="13" fill="#4b2e2c" stroke="#1c1411" stroke-width="4"/>` +
    `<path d="M38 5 H84" stroke="#3a2224" stroke-width="5" stroke-linecap="round"/></g>`;
  const FAN = `<svg viewBox="-100 -100 200 200">${[0, 90, 180, 270].map(a => `<g transform="rotate(${a})">${BLADE}</g>`).join("")}</svg>`;
  const STAR4 = `<svg viewBox="-10 -10 20 20"><path d="M0 -10 L2.2 -2.2 L10 0 L2.2 2.2 L0 10 L-2.2 2.2 L-10 0 L-2.2 -2.2Z" fill="#F2FFFB"/></svg>`;
  const WISP = `<svg viewBox="0 0 20 60" preserveAspectRatio="none"><path d="M10 58 C2 48 18 42 10 32 C2 22 18 16 10 4" fill="none" stroke="#EDE8F2" stroke-width="4" stroke-linecap="round"/></svg>`;

  fetch("assets/bg/scene.json").then(r => r.json()).then(build).catch(() => { /* the plate alone still reads */ });

  function build(S) {
    const room = document.createElement("div");
    room.className = "bwroom";
    scene.appendChild(room);
    const add = (tag, cls, parent = room) => { const e = document.createElement(tag); e.className = cls; parent.appendChild(e); return e; };
    const place = (e, [x, y, w, h]) => Object.assign(e.style, { left: pct(x), top: pct(y), width: pct(w), height: pct(h) });
    const imgs = [];
    const img = (src, box, cls) => {
      const e = add("img", cls);
      e.alt = ""; e.draggable = false; e.decoding = "async";
      e.src = "assets/" + src;
      if (box) place(e, box);
      imgs.push(e);
      return e;
    };
    // ---- the light layers, each with the opacity the ticker gives it
    const L = {};
    for (const l of S.layers || []) L[l.id] = { el: img(l.src, l.box, "bwl"), meta: l, op: -1 };
    const byKind = k => Object.values(L).filter(l => l.meta.kind === k);
    const signs = (S.signs || []).map((s, i) => ({
      id: s.id, cx: s.cx, layers: [L["neon_" + s.id], L["sheen_" + s.id]].filter(Boolean),
      lit: 1, f1: rr(.6, 1.4), f2: rr(1.7, 3.1), ph: rr(0, 6.28), next: 0, seq: null, i,
    }));
    const bulbs = byKind("bulbs").sort((a, b) => a.meta.group - b.meta.group);
    const foot = byKind("foot").sort((a, b) => a.meta.group - b.meta.group);
    const pools = byKind("pool");
    const haze = byKind("haze");
    const juke = byKind("juke").sort((a, b) => a.meta.group - b.meta.group);
    // ---- the beams: a cone of each lamp's colour hung from its lens, swung by CSS round the lens
    const beams = (S.beams || []).map((b, i) => {
      const e = img(b.src, null, "bwbeam");
      Object.assign(e.style, { left: pct(b.lens[0] - b.w / 2), top: pct(b.lens[1]), width: pct(b.w), height: pct(b.h) });
      e.style.setProperty("--r", b.deg + "deg");
      e.style.setProperty("--a", (3.5 + i * 1.2).toFixed(1) + "deg");
      e.style.setProperty("--d", (8.5 + i * 2.3).toFixed(1) + "s");
      e.style.setProperty("--o", (-i * 3.7).toFixed(1) + "s");
      return { el: e, op: -1, ph: i * 2.1 };
    });
    for (const [i, h] of haze.entries()) {
      h.el.classList.add("bwhaze");
      h.el.style.setProperty("--d", (38 + i * 17) + "s");
      h.el.style.setProperty("--o", (-i * 21) + "s");
      h.el.style.setProperty("--dx", (i ? -2.6 : 2.2) + "%");
      h.el.style.setProperty("--dy", (i ? 1.4 : -1.1) + "%");
    }
    const P = S.props || {};
    // ---- the ceiling fans: rod, turning blades, brass hub and a little lamp
    for (const [i, [x, y, r]] of (P.fans || []).entries()) {
      const f = add("i", "bwfan");
      Object.assign(f.style, { left: pct(x - r), top: pct(y - r * AR), width: pct(2 * r), height: pct(2 * r * AR) });
      f.innerHTML = `<b class="bwf-rod"></b><b class="bwf-disc"><b class="bwf-spin">${FAN}</b></b><b class="bwf-hub"></b><b class="bwf-lamp"></b><b class="bwf-glow"></b>`;
      f.querySelector(".bwf-spin").style.setProperty("--d", (3.6 + i * .55).toFixed(2) + "s");
      f.querySelector(".bwf-spin").style.setProperty("--o", (-rr(0, 3)).toFixed(2) + "s");
    }
    // ---- a shine over each gold record, one after another
    for (const [i, [x, y, r]] of (P.records || []).entries()) {
      const d = add("i", "bwrec");
      Object.assign(d.style, { left: pct(x - r), top: pct(y - r * AR), width: pct(2 * r), height: pct(2 * r * AR) });
      d.innerHTML = "<b></b>";
      d.firstChild.style.setProperty("--o", (i * .32).toFixed(2) + "s");
    }
    // ---- dust floating up through the light over the stage
    if (P.cone) {
      const [cx, cy, cw, ch] = P.cone;
      for (let i = 0; i < 22; i++) {
        const m = add("i", "bwmote");
        m.style.left = pct(cx + rr(.05, .95) * cw);
        m.style.top = pct(cy + rr(.08, .98) * ch);
        m.style.setProperty("--dx", rr(-1.1, 1.1).toFixed(2) + "cqw");
        m.style.setProperty("--dy", (-rr(2.5, 6)).toFixed(2) + "cqh");
        m.style.setProperty("--a", rr(.22, .55).toFixed(2));
        m.style.setProperty("--d", rr(8, 15).toFixed(1) + "s");
        m.style.setProperty("--o", (-rr(0, 15)).toFixed(1) + "s");
        m.style.setProperty("--s", rr(.6, 1.5).toFixed(2));
      }
    }
    // ---- glints on the back-lit bottles
    if (P.glints) {
      const [gx, gy, gw, gh] = P.glints, rows = P.glint_rows || [.15, .68];
      for (let i = 0; i < 7; i++) {
        const g = add("i", "bwglint");
        g.innerHTML = STAR4;
        g.style.left = pct(gx + rr(.04, .96) * gw);
        g.style.top = pct(gy + rows[i % rows.length] * gh + rr(-.03, .03) * gh);
        g.style.setProperty("--d", rr(4.2, 8.5).toFixed(2) + "s");
        g.style.setProperty("--o", (-rr(0, 8)).toFixed(2) + "s");
      }
    }
    // ---- steam off the coffee pot
    if (P.steam) for (let i = 0; i < 3; i++) {
      const w = add("i", "bwsteam");
      w.innerHTML = WISP;
      w.style.left = pct(P.steam[0] + (i - 1) * .0045);
      w.style.top = pct(P.steam[1]);
      w.style.setProperty("--d", (2.9 + i * .5).toFixed(2) + "s");
      w.style.setProperty("--o", (-i * 1.1).toFixed(2) + "s");
      w.style.setProperty("--k", i % 2 ? "-1" : "1");
    }

    // ---- the rooftop: the fireworks show (both bonuses since 2026-12-11; it was the Xtreme Bonus's alone)
    const roof = document.createElement("div");
    roof.className = "bwroof";
    scene.appendChild(roof);
    const FW = "assets/bg/xtreme_fireworks";
    let fw = null;                                   // made the first time the rooftop shows (never fetched before)
    const sync = () => {
      const on = xtreme();
      scene.classList.toggle("xtreme", on);
      if (on && !fw) {
        if (REDUCED) {                               // reduced motion: the show's still, no loop
          fw = new Image();
          fw.alt = "";
          fw.decoding = "async";
          fw.onload = () => fw.classList.add("on");
          fw.src = FW + ".webp";
        } else {
          fw = document.createElement("video");
          fw.muted = fw.loop = fw.playsInline = true;
          fw.preload = "auto";
          for (const a of ["muted", "loop", "playsinline", "disablepictureinpicture", "disableremoteplayback"]) fw.setAttribute(a, "");
          fw.innerHTML = `<source src="${FW}.webm" type='video/webm; codecs="vp9"'><source src="${FW}.mp4" type="video/mp4">`;
          fw.addEventListener("playing", () => fw.classList.add("on"), { once: true });   // fades in on its first frame
        }
        fw.className = "bwfwv";
        fw.setAttribute("aria-hidden", "true");
        roof.appendChild(fw);
      }
      if (fw && fw.tagName === "VIDEO") {
        if (on && !document.hidden) fw.play().catch(() => {});
        else fw.pause();
      }
    };
    new MutationObserver(sync).observe(document.body, { attributes: true, attributeFilter: ["class"] });
    document.addEventListener("visibilitychange", sync);
    sync();

    const setOp = (l, v) => {           // write only what changed (each write is a compositor update, not a paint)
      v = Math.round(Math.max(0, Math.min(1, v)) * 200) / 200;
      if (v !== l.op) { l.op = v; l.el.style.opacity = v; }
    };
    const REST = { pool: .85, haze: .55 };
    const atRest = () => {
      for (const l of Object.values(L)) setOp(l, l.meta.kind === "juke" ? (l.meta.group === 0 ? 1 : 0) : (REST[l.meta.kind] ?? 1));
      for (const b of beams) setOp(b, .6);
    };
    if (REDUCED) { scene.classList.add("still"); atRest(); return; }
    document.addEventListener("visibilitychange", () => scene.classList.toggle("bwpause", document.hidden));

    // ---- the clock: everything below is a function of time t (seconds) plus a few scheduled events
    let t = 0, last = 0, fadeIn = 0, surgeT = -1, surgeDur = 0, surgeN = 0, surgeK = 0, chaseStep = 0, chaseAt = 0, footStep = 0, footAt = 0;
    const tired = signs.length > 1 ? signs.reduce((m, s) => (s.cx > m.cx ? s : m), signs[0]) : null;   // the red boot
    for (const s of signs) s.next = rr(2, 7) + (s === tired ? 0 : rr(2, 9));
    // the sign behind the board only hums (no stutters of its own): the middle of the room stays the quietest zone
    for (const s of signs) s.calm = s.cx > .36 && s.cx < .64;
    // a sign's stutter: a list of [start, end] off-spells from now (a "dead" spell holds it dark for a moment)
    const stutter = (s, n, dead, from = 0) => {
      const seq = [];
      let x = from;
      for (let i = 0; i < n; i++) { const off = .04 + rnd() * .09; seq.push([x, x + off]); x += off + .06 + rnd() * .22; }
      if (dead) { const d = .45 + rnd() * .8; seq.push([x, x + d]); x += d + .09; seq.push([x, x + .07]); x += .07; }
      s.seq = { at: t, spells: seq, end: x };
    };
    const signLevel = s => {
      let v = .93 + .04 * Math.sin(t * s.f1 * 6.283 + s.ph) + .03 * Math.sin(t * s.f2 * 6.283 + s.ph * 1.7);   // the hum
      if (s.seq) {
        const dt = t - s.seq.at;
        if (dt > s.seq.end) s.seq = null;
        else for (const [a, b] of s.seq.spells) if (dt >= a && dt < b) { v = .04; break; }
      }
      return v;
    };
    WallFX.start = () => {              // the signs strike up one after another
      signs.forEach((s, i) => stutter(s, 2 + Math.floor(rnd() * 3), false, .15 + i * .32));
    };
    WallFX.surge = (k = 1, ms = 1600) => {
      if (xtreme()) return;
      surgeT = t; surgeDur = ms / 1000; surgeK = Math.min(1.5, k); surgeN = Math.round(3 + 2 * k);
    };
    if (started) WallFX.start();

    const frame = now => {
      requestAnimationFrame(frame);
      if (now - last < 32) return;                        // capped at ~30 Hz
      const dt = last ? Math.min(.1, (now - last) / 1000) : 0;
      last = now;
      if (xtreme()) { surgeT = -1; return; }          // (a surge fired as the Xtreme room opens is spent there)
      t += dt;
      fadeIn = Math.min(1, fadeIn + dt / .7);
      // a surge: every sign and bulb blinks together (k sets how many), the lamps flare
      let blink = 1, flare = 0;
      if (surgeT >= 0) {
        const u = (t - surgeT) / surgeDur;
        if (u >= 1) surgeT = -1;
        else { blink = (Math.floor(u * surgeN * 2) % 2) ? .05 : 1; flare = surgeK * Math.sin(Math.PI * u) * .5; }
      }
      // neon: hum + its own stutters
      for (const s of signs) {
        if (!s.seq && !s.calm && t > s.next) {
          stutter(s, 2 + Math.floor(rnd() * 4), s === tired && rnd() < .3);
          s.next = t + (s === tired ? rr(3, 8) : rr(7, 19));
        }
        const v = signLevel(s) * blink * fadeIn;
        for (const l of s.layers) setOp(l, v);
      }
      // bulbs: one group dips at a time, round and round; the footlights the other way, slower
      if (t >= chaseAt) { chaseStep++; chaseAt = t + .42; }
      if (t >= footAt) { footStep++; footAt = t + .66; }
      bulbs.forEach((b, g) => setOp(b, (g === chaseStep % bulbs.length ? .22 : 1) * blink * fadeIn));
      foot.forEach((b, g) => setOp(b, (g === (foot.length - 1 - footStep % foot.length) ? .3 : 1) * blink * fadeIn));
      // the stage: lamps breathe, beams swell and fade, haze steady
      pools.forEach((p, i) => setOp(p, (.74 + .16 * Math.sin(t * 6.283 / (7.5 + i * 1.9) + i * 2.2) + flare) * fadeIn));
      beams.forEach((b, i) => setOp(b, (.5 + .22 * Math.sin(t * 6.283 / (9.5 + i * 2.6) + b.ph) + flare * .8) * fadeIn));
      haze.forEach((h, i) => setOp(h, (.5 + .08 * Math.sin(t * 6.283 / (13 + i * 5)) + flare * .3) * fadeIn));
      // the jukebox: amber -> pink -> blue, each colour fading into the next (a 14 s round)
      if (juke.length) {
        const ph = t / 14 * juke.length;
        juke.forEach((j, i) => {
          const d = ((ph - i) % juke.length + juke.length) % juke.length;     // 0..n: how far past its peak
          const w = d < 1 ? 1 - d : d > juke.length - 1 ? d - (juke.length - 1) : 0;
          setOp(j, Math.sin(w * Math.PI / 2) * fadeIn);
        });
      }
    };
    // start once the layers are decoded, so nothing pops in half-way through a flicker
    Promise.all(imgs.map(e => e.decode ? e.decode().catch(() => {}) : null)).then(() => requestAnimationFrame(frame));
  }
})();
