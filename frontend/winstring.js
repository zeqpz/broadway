// Broadway on Nashville: the win line is a plucked guitar string (art bible section 7; owner, 2026-12-07: "redo the
// win line ... something more fitting in our game flow" - it was Power Outage's re-striking neon bolt).
//
// One canvas per cluster (the cluster sheet index.html's lineSheet() hands over), drawn only while something moves:
//   lead   the string's pins come up along the cluster, dull brass, and the first one lights (the anticipation);
//   slide  a bright glint runs symbol to symbol - off the mark slowly, fast through the middle, easing into the last
//          pin - and the string is laid behind it; each pin it reaches lights like a marquee bulb (a soft gold flash
//          and a four-point twinkle), and on desktop a few cartoon eighth-notes float up off two or three of them;
//   pluck  every stretch between two symbols rings as a standing wave the moment the glint has crossed it - a throw
//          of a few px under the envelope sin(pi s / len), its fundamental plus a touch of the second harmonic, each
//          stretch on its own pitch (a short one rings faster) and phase - with the blur of its swing drawn as a faint
//          lens and two ghost strings, dying away over ~0.9 s;
//   rest   it is drawn once, taut, and left alone (no re-striking); clearWinLine() fades the sheet out.
// The string: a warm metal core with its winding (a fine dash pattern = short ticks across it), a thin bright edge on
// its UPPER LEFT (the key light, art/scene_map.yaml) and a soft ink underside down-right so it reads over bright
// symbols, in a soft additive glow of its own colour: gold-wound bronze for the premiums (H1-H7), bright nickel for
// the lows (L1, L3, L4). Phones: the same string and pluck at 30 fps, then still - no notes, nothing beside the one
// canvas. Reduced motion or a hidden tab: the resting string, drawn once. Every cosmetic choice (phases, which pins
// throw notes) is seeded from the cluster itself - symbol and cells, i.e. the book - so a replay plays the same.
(function () {
  "use strict";

  const METAL = {
    gold: {     // gold-wound bronze: a wound string, so a heavy one, and a lower note
      core: "#c88935", wind: "rgba(96, 54, 14, .62)", hi: "rgba(255, 243, 208, .95)", lens: "200, 137, 53",
      glow: "240, 178, 58", width: 4.4, dash: [1.15, 1.55], rate: .749,
    },
    nickel: {   // bright nickel: a lighter string, a higher note
      core: "#c6ccd3", wind: "rgba(72, 80, 92, .5)", hi: "rgba(255, 255, 255, .96)", lens: "198, 204, 211",
      glow: "226, 232, 242", width: 3.5, dash: [.95, 1.3], rate: 1,
    },
  };
  const INK = "28, 20, 17";                 // #1c1411, the bible's ink
  const CREAM = "#f4e7c9";
  const PIN_DULL = "#a5732a", PIN_DULL_HI = "#d6a64e", PIN_LIT = "#ffcf62", PIN_LIT_HI = "#fff6dc";
  const PENTA = [1, 1.122, 1.26, 1.498, 1.682];   // the pluck climbs the major pentatonic with the cluster's size
  const TWO_PI = Math.PI * 2;

  // a seeded random stream (FNV-1a of the cluster's text into mulberry32)
  function rngFrom(str) {
    let h = 2166136261 >>> 0;
    for (let i = 0; i < str.length; i++) { h ^= str.charCodeAt(i); h = Math.imul(h, 16777619); }
    let a = h >>> 0;
    return () => {
      a = (a + 0x6D2B79F5) >>> 0;
      let t = Math.imul(a ^ (a >>> 15), a | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  // CSS cubic-bezier as a function of progress
  function bez(x1, y1, x2, y2) {
    const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx, cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
    const X = t => ((ax * t + bx) * t + cx) * t, Y = t => ((ay * t + by) * t + cy) * t, dX = t => (3 * ax * t + 2 * bx) * t + cx;
    return x => {
      if (x <= 0) return 0;
      if (x >= 1) return 1;
      let t = x;
      for (let i = 0; i < 8; i++) { const e = X(t) - x, d = dX(t); if (Math.abs(e) < 1e-6 || Math.abs(d) < 1e-6) break; t -= e / d; }
      return Y(Math.min(1, Math.max(0, t)));
    };
  }
  const SLIDE_EASE = bez(.42, 0, .18, 1);   // a beat to get going, fast through the middle, easing into the last pin
  const backOut = p => { const c = 1.9; p -= 1; return 1 + (c + 1) * p * p * p + c * p * p; };

  // the eighth-notes, flat cartoon: one with its flag, and a beamed pair (unit space, the head at 0,0, ~20 tall)
  let NOTES = null;
  function notes() {
    if (NOTES || typeof Path2D === "undefined") return NOTES;
    const one = new Path2D();
    one.ellipse(0, 0, 4.7, 3.4, -.38, 0, TWO_PI);
    one.rect(3.1, -17.2, 2, 16.6);
    one.moveTo(5.1, -17.2); one.bezierCurveTo(6.2, -13.2, 11.6, -12.4, 10.2, -5.4); one.bezierCurveTo(9.6, -8.8, 7.6, -10.6, 5.1, -11.2); one.closePath();
    const two = new Path2D();
    two.ellipse(-5.6, 1.4, 4.5, 3.25, -.38, 0, TWO_PI);
    two.ellipse(7.4, -.8, 4.5, 3.25, -.38, 0, TWO_PI);
    two.rect(-2.6, -15.4, 1.9, 16.2); two.rect(10.3, -17.6, 1.9, 16.2);
    two.moveTo(-2.6, -15.4); two.lineTo(12.2, -17.6); two.lineTo(12.2, -13.4); two.lineTo(-2.6, -11.2); two.closePath();
    return (NOTES = [one, two]);
  }

  function draw(positions, E) {
    if (!positions || positions.length < 2) return 0;
    const PH = !!E.mobile;
    const pts = positions.map(p => {
      const y = Math.min(Math.max(p.row - 1, 0), E.rows - 1), c = E.centre(p.reel, y);
      return { x: c.x - E.pad, y: c.y - E.pad, reel: p.reel, row: p.row, w: c.w || 0, name: E.sym(p.reel, y) || "" };
    });
    // the path: the order the bolt took - the cluster's top-left symbol first, then always the nearest one not yet
    // visited, so it threads the shape
    const left = pts.sort((a, b) => a.reel - b.reel || a.row - b.row);
    const path = [left.shift()];
    while (left.length) {
      const last = path[path.length - 1];
      let bi = 0, bd = Infinity;
      left.forEach((q, i) => { const d = Math.abs(q.x - last.x) + Math.abs(q.y - last.y); if (d < bd) { bd = d; bi = i; } });
      path.push(left.splice(bi, 1)[0]);
    }
    const n = path.length;
    const name = (path.find(p => p.name) || { name: "" }).name;
    const M = /^L/.test(name) ? METAL.nickel : METAL.gold;
    const rnd = rngFrom(name + "|" + path.map(p => p.reel + "," + p.row).join(";"));
    // the board's cell (layout px), as the scale of everything; phones draw the board at ~1/3 size, so the string
    // gets 1.5x there or it reads as a hairline
    const sc = Math.max(.6, Math.min(2, (path[0].w || 150) / 150)) * (PH ? 1.5 : 1);
    const W = M.width * sc;

    // its stretches, symbol to symbol: length, direction, and how each rings
    const segs = [];
    let total = 0;
    for (let i = 0; i < n - 1; i++) {
      const a = path[i], b = path[i + 1], dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy) || 1;
      segs.push({
        a, b, L, ux: dx / L, uy: dy / L, s0: total,
        amp: Math.min(9, 2.6 + L * .018) * sc,            // a few px of throw, more on a long stretch
        f: Math.max(9, Math.min(17, 7 + 1500 / L)),       // Hz (at tempo 1): a short stretch rings faster
        ph: rnd() * .5, ph2: rnd() * TWO_PI,              // a slight phase offset each
        N: Math.max(8, Math.min(48, Math.ceil(L / (6 * sc)))),
        at: 0,
      });
      total += L;
    }

    // the sheet: the path's box, with room for the glow, the pins' flashes and (desktop) the notes rising
    const PAD = (PH ? 40 : 60) * sc, TOP = PH ? PAD : PAD + 56 * sc;
    const xs = path.map(p => p.x), ys = path.map(p => p.y);
    const bx = Math.min(...xs) - PAD, by = Math.min(...ys) - TOP;
    const bw = Math.max(...xs) + PAD - bx, bh = Math.max(...ys) + PAD - by;
    const sh = E.sheet();
    const fit = parseFloat(getComputedStyle(document.documentElement).getPropertyValue("--fit")) || 1;
    const k = Math.max(1, Math.min(2, (devicePixelRatio || 1) * fit));
    Object.assign(sh.el.style, { left: bx + "px", top: by + "px", width: bw + "px", height: bh + "px" });
    const cv = sh.paint;
    cv.width = Math.round(bw * k); cv.height = Math.round(bh * k);
    const g = E.ctx(cv);
    if (!g) return 0;   // (the safety net) no canvas for the line: the cluster still pays and pops
    sh.el.classList.add("on");

    // the beat: the bolt's own length, so a cluster's moment is as long as it was
    const D = Math.min(E.maxMs, 260 + total * .55);   // ms at tempo 1
    const T = E.tempo(), dur = D * T;
    const LEAD = 70 * T;                              // the pins come up and the first one lights
    const SLIDE = Math.max(120, dur * .5);            // the glint's run, first pin to last
    const TAU = 300 * T;                              // the pluck dies away: e^-3 by ~0.9 s
    const FLASH = 440 * T, NOTE_MS = 1350 * T;
    // when the glint reaches each pin (the ease inverted), and so when each stretch is plucked
    const S = [0];
    for (const sg of segs) S.push(sg.s0 + sg.L);
    const lit = S.map((s, i) => {
      if (!i) return 0;
      let lo = 0, hi = 1;
      for (let j = 0; j < 22; j++) { const m = (lo + hi) / 2; if (SLIDE_EASE(m) * total < s) lo = m; else hi = m; }
      return LEAD + SLIDE * hi;
    });
    segs.forEach((sg, i) => { sg.at = lit[i + 1]; });
    // (desktop) the notes: off two or three of the pins, chosen by the cluster's seed
    const flock = [];
    if (!PH && notes()) {
      const at = n >= 4 ? [Math.round((n - 1) * (.22 + rnd() * .14)), Math.round((n - 1) * (.58 + rnd() * .14)), n - 1]
                         : n === 3 ? [1, 2] : [0, 1];
      [...new Set(at)].forEach((i, j) => flock.push({
        i, t0: lit[i] + 40 * T, kind: (j + (rnd() < .5 ? 1 : 0)) % 2, side: rnd() < .5 ? -1 : 1,
        sway: rnd() * TWO_PI, rise: (50 + rnd() * 16) * sc, size: (1.3 + rnd() * .2) * sc,
      }));
    }
    const END = PH ? LEAD + SLIDE + 2.6 * TAU
                   : Math.max(LEAD + SLIDE + 3.3 * TAU, lit[n - 1] + FLASH, ...flock.map(f => f.t0 + NOTE_MS));

    // ---- drawing
    const envAt = (sg, e) => {   // how hard a stretch is still ringing, 0..1
      const t = e - sg.at;
      return t < 0 ? 0 : Math.exp(-t / TAU);
    };
    const throwAt = (sg, s, e) => {   // its sideways throw s px along it, e ms in
      const t = e - sg.at;
      if (t < 0) return 0;
      const env = Math.exp(-t / TAU);
      if (env < .02) return 0;
      const tt = t / T / 1000;   // seconds at tempo 1: Rapid plays the same wave, faster
      return sg.amp * env * (Math.sin(Math.PI * s / sg.L) * Math.sin(TWO_PI * sg.f * tt + sg.ph)
        + .3 * env * Math.sin(TWO_PI * s / sg.L) * Math.sin(2 * TWO_PI * sg.f * tt + sg.ph2));
    };
    const ringing = (sg, e) => e >= sg.at && e - sg.at < 3.6 * TAU;
    // the string from s1 to s2 px along it as it lies e ms in; lens: +1 / -1 draws the swing's edge instead
    const stringPath = (e, s1, s2, lens) => {
      const p = new Path2D();
      let started = false;
      for (const sg of segs) {
        const a = Math.max(s1, sg.s0) - sg.s0, b = Math.min(s2, sg.s0 + sg.L) - sg.s0;
        if (b <= a) continue;
        const live = ringing(sg, e), N = live ? Math.max(2, Math.ceil((b - a) / sg.L * sg.N)) : 1;
        const edge = lens ? lens * envAt(sg, e) * sg.amp : 0;
        if (lens && !live) continue;
        for (let j = 0; j <= N; j++) {
          const s = a + (b - a) * j / N;
          const d = !live ? 0 : lens ? edge * Math.sin(Math.PI * s / sg.L) : throwAt(sg, s, e);
          const x = sg.a.x + sg.ux * s - sg.uy * d, y = sg.a.y + sg.uy * s + sg.ux * d;
          if (!started || (lens && j === 0)) { p.moveTo(x, y); started = true; } else p.lineTo(x, y);
        }
      }
      return p;
    };
    const lensPath = (sg, e) => {   // the blur of a stretch's swing: from one extreme to the other and back
      const p = new Path2D(), edge = envAt(sg, e) * sg.amp;
      for (let j = 0; j <= sg.N; j++) {
        const s = sg.L * j / sg.N, d = edge * Math.sin(Math.PI * s / sg.L);
        const x = sg.a.x + sg.ux * s - sg.uy * d, y = sg.a.y + sg.uy * s + sg.ux * d;
        if (j) p.lineTo(x, y); else p.moveTo(x, y);
      }
      for (let j = sg.N; j >= 0; j--) {
        const s = sg.L * j / sg.N, d = -edge * Math.sin(Math.PI * s / sg.L);
        p.lineTo(sg.a.x + sg.ux * s - sg.uy * d, sg.a.y + sg.uy * s + sg.ux * d);
      }
      p.closePath();
      return p;
    };
    const headXY = s => {
      for (const sg of segs) if (s <= sg.s0 + sg.L) { const u = s - sg.s0; return [sg.a.x + sg.ux * u, sg.a.y + sg.uy * u]; }
      return [path[n - 1].x, path[n - 1].y];
    };
    const glow = (x, y, r, rgb, a) => {
      const gr = g.createRadialGradient(x, y, 0, x, y, r);
      gr.addColorStop(0, `rgba(255, 248, 228, ${a.toFixed(3)})`);
      gr.addColorStop(.3, `rgba(${rgb}, ${(a * .6).toFixed(3)})`);
      gr.addColorStop(1, `rgba(${rgb}, 0)`);
      g.fillStyle = gr; g.fillRect(x - r, y - r, r * 2, r * 2);
    };
    const twinkle = (x, y, R, rot, a) => {   // a four-point star, long thin points
      g.save(); g.translate(x, y); g.rotate(rot);
      g.beginPath();
      for (let i = 0; i < 8; i++) { const an = i * Math.PI / 4, rr = i % 2 ? R * .17 : R; g.lineTo(Math.cos(an) * rr, Math.sin(an) * rr); }
      g.closePath();
      g.fillStyle = `rgba(255, 244, 214, ${a.toFixed(3)})`; g.fill();
      g.restore();
    };
    const pin = (x, y, on, s) => {   // a small marquee bulb holding the string: dull brass, or lit gold
      const r = 5.4 * sc * s;
      g.beginPath(); g.arc(x, y, r + 1.6 * sc, 0, TWO_PI); g.fillStyle = `rgba(${INK}, .9)`; g.fill();
      g.beginPath(); g.arc(x, y, r, 0, TWO_PI); g.fillStyle = on ? PIN_LIT : PIN_DULL; g.fill();
      g.beginPath(); g.arc(x - r * .34, y - r * .38, r * .36, 0, TWO_PI); g.fillStyle = on ? PIN_LIT_HI : PIN_DULL_HI; g.fill();
    };
    const note = f => {   // one eighth-note on its way up, e ms after it left its pin
      return (e) => {
        const p = (e - f.t0) / NOTE_MS;
        if (p <= 0 || p >= 1) return;
        const q = 1 - (1 - p) * (1 - p), P = path[f.i];
        const x = P.x + f.side * (8 * sc + 10 * sc * q) + Math.sin(f.sway + p * Math.PI * 1.7) * 4.5 * sc;
        const y = P.y - 10 * sc - f.rise * q;
        const a = p < .12 ? p / .12 : p > .55 ? Math.max(0, (1 - p) / .45) : 1;
        const s = f.size * (p < .16 ? .55 + .5 * backOut(p / .16) : 1);
        g.save(); g.globalAlpha = a; g.translate(x, y); g.rotate(f.side * .2 * Math.sin(f.sway + p * 5.2)); g.scale(s, s);
        g.lineJoin = "round"; g.lineWidth = 2.6; g.strokeStyle = `rgb(${INK})`; g.stroke(NOTES[f.kind]);
        g.fillStyle = CREAM; g.fill(NOTES[f.kind]);
        g.restore();
      };
    };
    const flying = flock.map(note);

    const paint = e => {   // e: ms in; Infinity = at rest
      const rest = e === Infinity;
      g.setTransform(1, 0, 0, 1, 0, 0); g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
      g.clearRect(0, 0, cv.width, cv.height);
      g.setTransform(k, 0, 0, k, -bx * k, -by * k);
      g.lineJoin = "round"; g.lineCap = "round";
      const head = rest ? total : e <= LEAD ? 0 : e >= LEAD + SLIDE ? total : total * SLIDE_EASE((e - LEAD) / SLIDE);
      const sliding = !rest && e < LEAD + SLIDE;
      let ring = 0;
      if (!rest) for (const sg of segs) ring = Math.max(ring, envAt(sg, e) * (e >= sg.at ? 1 : 0));
      const heat = rest ? .62 : sliding ? 1 : .62 + .38 * ring;   // the glow: full while it slides and rings, softer at rest
      if (head > .5) {
        const str = stringPath(rest ? Infinity : e, 0, head);
        // its ink underside, away from the key light (down and to the right)
        g.save(); g.translate(.9 * sc, 1.8 * sc);
        g.lineWidth = W + 9 * sc; g.strokeStyle = `rgba(${INK}, .16)`; g.stroke(str);
        g.lineWidth = W + 3.4 * sc; g.strokeStyle = `rgba(${INK}, .46)`; g.stroke(str);
        g.restore();
        // a soft glow of its own colour
        g.globalCompositeOperation = "lighter";
        g.lineWidth = 22 * sc; g.strokeStyle = `rgba(${M.glow}, ${(.06 * heat).toFixed(3)})`; g.stroke(str);
        g.lineWidth = 10 * sc; g.strokeStyle = `rgba(${M.glow}, ${(.15 * heat).toFixed(3)})`; g.stroke(str);
        // the blur of its swing: a faint lens and its two edges, on every stretch still ringing
        if (!rest) for (const sg of segs) {
          if (!ringing(sg, e)) continue;
          const env = envAt(sg, e);
          if (env * sg.amp < .35) continue;
          g.fillStyle = `rgba(${M.lens}, ${(.2 * env).toFixed(3)})`; g.fill(lensPath(sg, e));
          g.lineWidth = Math.max(1, W * .55);
          g.strokeStyle = `rgba(${M.lens}, ${(.4 * env).toFixed(3)})`;
          g.stroke(stringPath(e, sg.s0, sg.s0 + sg.L, 1)); g.stroke(stringPath(e, sg.s0, sg.s0 + sg.L, -1));
        }
        g.globalCompositeOperation = "source-over";
        // the core, its winding (short ticks across it), and the bright edge the key light catches (upper left)
        g.lineWidth = W; g.strokeStyle = M.core; g.stroke(str);
        g.lineCap = "butt"; g.setLineDash(M.dash.map(v => v * sc)); g.strokeStyle = M.wind; g.stroke(str);
        g.setLineDash([]); g.lineCap = "round";
        g.save(); g.translate(-.3 * W, -.36 * W);
        g.lineWidth = Math.max(.8, W * .3); g.strokeStyle = M.hi; g.stroke(str);
        g.restore();
        if (sliding && e > LEAD) {   // the glint: a hot stretch behind it and a bright head
          g.globalCompositeOperation = "lighter";
          for (const [len, a] of [[70, .22], [36, .38], [14, .6]]) {
            g.lineWidth = W + 2.4 * sc; g.strokeStyle = `rgba(255, 238, 196, ${a})`;
            g.stroke(stringPath(e, Math.max(0, head - len * sc), head));
          }
          const [hx, hy] = headXY(head);
          glow(hx, hy, 26 * sc, M.glow, .95);
          twinkle(hx, hy, 15 * sc, e / 180, .9);
          g.globalCompositeOperation = "source-over";
        }
      }
      // the pins: dull brass until the glint reaches them, then a lit bulb with a flash and a twinkle
      const up = rest ? 1 : Math.min(1, e / (LEAD + 60 * T));
      for (let i = 0; i < n; i++) {
        const P = path[i], on = rest || e >= lit[i], t = rest ? Infinity : e - lit[i];
        if (on) {
          g.globalCompositeOperation = "lighter";
          glow(P.x, P.y, 13 * sc, "240, 178, 58", .34);                       // the bulb's own steady light
          if (t < FLASH) {
            const p = t / FLASH, fall = (1 - p) * (1 - p);
            glow(P.x, P.y, (20 + 16 * Math.sqrt(p)) * sc, "240, 178, 58", .8 * fall);
            const tw = p < .3 ? backOut(p / .3) : 1 - (p - .3) / .7;
            twinkle(P.x, P.y, 17 * sc * Math.max(0, tw), .2 + p * .9, .95 * Math.min(1, fall * 1.4));
          }
          g.globalCompositeOperation = "source-over";
        }
        const pop = on && t < 220 * T ? 1 + .4 * Math.exp(-t / (60 * T)) * Math.cos(t / (38 * T)) : up < 1 ? backOut(up) * .9 : on ? 1 : .9;
        g.globalAlpha = on ? 1 : .9 * up;
        pin(P.x, P.y, on, pop);
        g.globalAlpha = 1;
      }
      if (!rest) for (const fly of flying) fly(e);
    };

    if (E.reduced || document.hidden) { paint(Infinity); return 0; }
    // the pluck you hear: one strum as the glint lands - the tier's note (lower for the heavy gold-wound string),
    // climbing the pentatonic with the cluster's size, and its fifth a hair behind - "flip" is a pitched, decaying
    // pluck; both kept under the spray hiss it replaces
    const deg = PENTA[Math.min(PENTA.length - 1, Math.max(0, Math.floor((n - 5) / 3)))];
    const strum = (rate, gain) => {
      const s = E.sfx("flip", rate);
      if (s && s._gain) s._gain.gain.value *= gain;
    };
    let plucked = false;
    const pluck = () => {
      if (plucked) return;
      plucked = true;
      strum(M.rate * deg, .55);
      setTimeout(() => strum(M.rate * deg * 1.498, .34), 28 * T);
    };

    // Its own clock, capped: it starts on the first frame, not on the call, and never moves more than 50 ms in one
    // frame - the cluster's own start (the camera leaning in, the tiles lighting) can hold the page's rendering for
    // a few hundred ms, and the slide would be over before anyone saw it; this way it waits, then plays.
    const STEP = PH ? 31 : 15.5;   // drawn at 60 fps (30 on a phone), however fast the screen runs
    let t0 = -1, prev = 0, e = 0, drawnAt = -1e9;
    const frame = now => {
      sh.raf = 0;
      if (!sh.el.classList.contains("on")) return;   // fading out with its cluster: the last frame stands
      if (t0 < 0) t0 = prev = now;
      e += Math.min(50, Math.max(0, now - prev)); prev = now;
      if (e >= LEAD + SLIDE) pluck();
      if (e >= END) { paint(Infinity); return; }       // at rest: drawn once more and left alone
      if (now - drawnAt >= STEP) { drawnAt = now; paint(e); }
      sh.raf = requestAnimationFrame(frame);
    };
    paint(0);   // the first pin, lit, until the first frame
    sh.raf = requestAnimationFrame(frame);
    // rAF stalls in a hidden tab: if no frame has come by the time it should have landed, it is laid at rest
    sh.land = setTimeout(() => {
      if (sh.el.classList.contains("on") && t0 < 0 && document.hidden) { cancelAnimationFrame(sh.raf); sh.raf = 0; paint(Infinity); }
    }, LEAD + SLIDE + 400);
    return D + 200;
  }

  window.WinString = { draw };
})();
