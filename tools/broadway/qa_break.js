// Film the v3 break (index.html burstIcon with SYM_BREAK): bursts one tile of each symbol on the board with the game's
// own burstIcon(burstMeasure(...)) + the cell's .explode strain; the burst canvas is read back every ~50 ms.
// usage: node tools/broadway/qa_break.js [phone]   (mock RGS on 8822) -> %TEMP%/broadway_qa/break[_phone]/ (fx_*.png + board.png)
const path = require("path"), fs = require("fs");
const { chromium } = require(path.join(__dirname, "..", "..", "..", ".tools", "pw", "node_modules", "playwright"));
const [phone] = process.argv.slice(2);
const OUT = path.join(require("os").tmpdir(), "broadway_qa", "break" + (phone ? "_phone" : "")) + "/";
fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
(async () => {
  const b = await chromium.launch({ channel: "chrome" });
  const ctx = await b.newContext(phone ? { viewport: { width: 390, height: 844 }, deviceScaleFactor: 3, isMobile: true, hasTouch: true }
                                       : { viewport: { width: 1600, height: 900 } });
  const p = await ctx.newPage();
  const errs = [];
  p.on("pageerror", e => errs.push("pageerror " + e.message));
  p.on("console", m => { if (m.type() === "error") errs.push("console " + m.text()); });
  p.on("response", r => { if (r.status() >= 400) errs.push(r.status() + " " + r.url()); });
  await p.goto(`http://localhost:8822/index.html?sessionID=qa&rgs_url=http://localhost:8822&lang=en&device=${phone ? "mobile" : "desktop"}`);
  await p.waitForTimeout(6000);
  await p.mouse.click(phone ? 195 : 800, phone ? 600 : 450);   // the intro's "click to play"
  await p.waitForTimeout(3500);
  const picked = await p.evaluate(() => {
    const seen = new Set(), cells = [];
    for (let r = 0; r < REELS; r++) for (let y = 0; y < ROWS; y++) {
      const n = shownSym[r][y] && shownSym[r][y].name;
      if (n && !seen.has(n)) { seen.add(n); cells.push([r, y, n]); }
    }
    return cells;
  });
  // the burst layer read back in the page every ~50 ms (a screenshot loop is far too slow for a ~1 s break), then laid
  // over a still of the board taken once the burst is over (the tiles gone, as in play)
  const shots = await p.evaluate(async cells => {
    cells.forEach(([r, y], i) => setTimeout(() => { burstIcon(burstMeasure(r, y, shownSym[r][y])); cellEls[r][y].classList.add("explode"); }, i * 30));
    const out = [], t0 = performance.now();
    await new Promise(res => {
      const grab = () => {
        if (shardCanvas) out.push([Math.round(performance.now() - t0), shardCanvas.toDataURL("image/png")]);
        if (performance.now() - t0 < 1500) setTimeout(grab, 50); else res();
      };
      grab();
    });
    const c = shardCanvas.getBoundingClientRect();
    return { out, box: [c.x, c.y, c.width, c.height] };
  }, picked);
  await p.waitForTimeout(400);
  const bgPath = OUT + "board.png";
  await p.screenshot({ path: bgPath, clip: { x: shots.box[0], y: shots.box[1], width: shots.box[2], height: shots.box[3] } });
  shots.out.forEach(([ms, url], i) => fs.writeFileSync(OUT + "fx_" + String(i).padStart(3, "0") + "_" + ms + "ms.png", Buffer.from(url.split(",")[1], "base64")));
  const nf = shots.out.length;
  console.log("burst", picked.map(c => c[2]).join(" "), "| frames", nf, errs.length ? errs.slice(0, 10) : "no errors");
  await b.close();
})();
