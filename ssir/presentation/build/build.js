// Builds ../regime_detection.pptx (v2: dark editorial design, Morph transitions).
// Run:  cd ~/ssir/presentation/build && NODE_PATH=$PWD/node_modules node build.js
// Objects named "!!x" on adjacent slides are matched by PowerPoint's Morph transition.
// Morph needs PowerPoint 2019 / 365; older versions fall back to a fade.
const fs = require("fs");
const pptxgen = require("pptxgenjs");
const JSZip = require("jszip");
const { applyTheme } = require("/home/kronos/.claude/skills/synced/f83bb75e-22d9-46c8-81df-ecc0a553bf03_04b4cf69-c5a2-4140-86ef-869b388602ed/pptx/scripts/apply_theme.js");

const D = __dirname;
const OUT = `${D}/../regime_detection.pptx`;
const IMG = {
  hmm: [`${D}/img/hmm_dark.png`, 2250 / 987], wk: [`${D}/img/wk_dark.png`, 2272 / 941], mem: [`${D}/img/mem_dark.png`, 2285 / 871],
  dash: `${D}/img/grafana_full.png`, obsBack: `${D}/img/obs_backdrop.png`, obsFull: `${D}/img/obs_full.png`,
};
const BARCODE = JSON.parse(fs.readFileSync(`${D}/barcode.json`, "utf8")).v;

const P = {
  bg: "0A0C12", ink: "ECEEF3", dim: "8A90A2", faint: "4A5064", line: "232836", panel: "10131B", ghost: "151925",
  amber: "F0A04B", teal: "4FC3C7", red: "E5534B",
  bronze: "C98A55", silver: "B9BFCA", gold: "E6C25C",
};
const THEME = {
  name: "Regimes Dark", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: {
    dk1: P.bg, lt1: P.ink, dk2: P.panel, lt2: P.dim,
    accent1: P.amber, accent2: P.teal, accent3: P.red, accent4: P.dim,
    accent5: P.faint, accent6: P.silver, hlink: P.teal, folHlink: P.amber,
  },
};
const HEAD = "Cambria", BODY = "Calibri", LIGHT = "Calibri Light", MONO = "Consolas";
const W = 13.333, H = 7.5, M = 0.8, CW = W - 2 * M;

const lerp = (a, b, t) => {
  const h = (s, i) => parseInt(s.slice(i, i + 2), 16);
  return [0, 2, 4].map((i) => Math.round(h(a, i) + (h(b, i) - h(a, i)) * t).toString(16).padStart(2, "0")).join("").toUpperCase();
};

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE";
  pres.theme = { headFontFace: HEAD, bodyFontFace: BODY };
  pres.title = "Detecting market regimes";

  pres.defineSlideMaster({
    title: "BASE", background: { color: P.bg },
    slideNumber: { x: W - M - 0.8, y: 6.95, w: 0.8, h: 0.3, fontFace: MONO, fontSize: 9, color: P.faint, align: "right" },
  });
  pres.defineSlideMaster({ title: "BARE", background: { color: P.bg } });

  // ---------- helpers ----------
  const DUR = {};           // slide number -> morph duration (ms)
  let n = 0, section = null;
  const newSection = (t) => { section = t; pres.addSection({ title: t }); };
  const slide = (o = {}) => {
    const s = pres.addSlide({ masterName: o.bare ? "BARE" : "BASE", sectionTitle: section });
    n += 1;
    if (n > 1) DUR[n] = o.dur ?? 900;
    return s;
  };
  const T = (s, text, o) => s.addText(text, { isTextBox: true, fontFace: BODY, color: P.dim, fontSize: 16, valign: "top", margin: 0, ...o });
  const mono = (s, text, o) => T(s, text, { fontFace: MONO, fontSize: 10, charSpacing: 2, color: P.dim, ...o });
  const eyebrow = (s, text) => mono(s, text, { x: M, y: 0.5, w: 9, h: 0.3, objectName: "!!eyebrow" });
  const title = (s, text, o = {}) => T(s, text, { x: M, y: 0.82, w: CW, h: 0.9, fontFace: HEAD, fontSize: 32, color: P.ink, objectName: "!!title", ...o });
  const rule = (s, x, y, w, color = P.line, o = {}) => s.addShape(pres.shapes.LINE, { x, y, w, h: 0, line: { color, width: 0.75 }, ...o });
  const vrule = (s, x, y, h, color = P.line, o = {}) => s.addShape(pres.shapes.LINE, { x, y, w: 0, h, line: { color, width: 0.75 }, ...o });
  const rect = (s, x, y, w, h, fill, o = {}) => s.addShape(pres.shapes.RECTANGLE, { x, y, w, h, fill: fill ? { color: fill } : { type: "none" }, line: { type: "none" }, ...o });
  const stat = (s, x, y, w, big, label, o = {}) => {
    const size = o.size ?? 44, bh = size / 72 * 1.2;
    T(s, big, { x, y, w, h: bh, fontFace: HEAD, fontSize: size, color: o.color ?? P.ink, valign: "bottom", objectName: o.name && `!!${o.name}-v` });
    T(s, label, { x, y: y + bh + 0.08, w, h: 0.6, fontSize: o.lsize ?? 14, color: P.dim, objectName: o.name && `!!${o.name}-l` });
  };
  const statement = (eb, big, sub, notes) => {
    const s = slide({ dur: 1100 });
    eyebrow(s, eb);
    rect(s, M, 2.55, 0.6, 0.04, P.amber, { objectName: "!!accent" });
    T(s, big, { x: M, y: 2.8, w: 11, h: 1.6, fontFace: HEAD, fontSize: 54, color: P.ink });
    T(s, sub, { x: M, y: 4.5, w: 8.6, h: 1.4, fontFace: LIGHT, fontSize: 20, color: P.dim });
    if (notes) s.addNotes(notes);
    return s;
  };

  // signature strip: SPY P(turbulent), one bar per month 2007-2026
  const barcode = (s, y0, maxH, minH = 0.05) => {
    const step = CW / BARCODE.length, bw = step * 0.62;
    BARCODE.forEach((p, i) => {
      const h = minH + maxH * p;
      rect(s, M + i * step, y0 - h, bw, h, lerp("262B3A", P.amber, Math.pow(p, 1.3)), { objectName: `!!bc${i}` });
    });
  };

  // agenda (k = 0: all equal; k = 1..3: recap with part k highlighted)
  const PARTS = [
    ["01", "Reconciliation", "The trader's moat. What Binance sends, why that's hard, and how we keep a book we can trust."],
    ["02", "Pipeline", "A data pipeline you can replay. Spark, bronze / silver / gold, Azure, and Prometheus as proof."],
    ["03", "Methods", "Regime detection. Simple models first, each tested honestly, then run live."],
  ];
  const agenda = (k) => {
    const s = slide({ dur: 1200 });
    eyebrow(s, k ? `CONTENTS  ·  ${k} / 3` : "CONTENTS");
    title(s, "Three parts, built in parallel");
    PARTS.forEach(([num, name, body], i) => {
      const x = M + i * 3.95, on = !k || k === i + 1;
      T(s, num, { x, y: 2.15, w: 3.5, h: 1.3, fontFace: HEAD, fontSize: 80, color: on ? P.amber : P.faint, valign: "bottom", objectName: `!!n${i + 1}` });
      rule(s, x, 3.7, 3.55, on ? P.dim : P.line, { objectName: `!!nr${i + 1}` });
      T(s, name, { x, y: 3.9, w: 3.55, h: 0.6, fontFace: HEAD, fontSize: 28, color: on ? P.ink : P.faint, objectName: `!!np${i + 1}` });
      T(s, body, { x, y: 4.6, w: 3.4, h: 1.5, fontSize: 15, color: on ? P.dim : P.faint });
    });
    return s;
  };
  const divider = (k, name, sub, o = {}) => {
    const s = slide({ dur: 1400, bare: !!o.backdrop });
    if (o.backdrop) s.addImage({ path: o.backdrop, x: 0, y: 0, w: W, h: H });
    T(s, PARTS[k - 1][0], { x: W - 7.2, y: 0.6, w: 6.6, h: 5.2, fontFace: HEAD, fontSize: 320, color: o.backdrop ? "1E2330" : P.ghost, align: "right", valign: "bottom", objectName: `!!n${k}` });
    mono(s, `PART ${PARTS[k - 1][0]} / 03`, { x: M, y: 0.5, w: 6, h: 0.3, objectName: "!!eyebrow" });
    rect(s, M, 2.55, 0.6, 0.04, P.amber, { objectName: "!!accent" });
    T(s, name, { x: M, y: 2.75, w: 9, h: 1.2, fontFace: HEAD, fontSize: 60, color: P.ink, objectName: `!!np${k}` });
    T(s, sub, { x: M, y: 4.05, w: 7.2, h: 1.2, fontFace: LIGHT, fontSize: 22, color: P.dim });
    if (o.notes) s.addNotes(o.notes);
    return s;
  };

  // =====================================================================
  // Opening
  // =====================================================================
  newSection("Opening");
  let s = slide({ bare: true });
  mono(s, "PROJECT ELECTIVE  ·  DECEMBER 2026", { x: M, y: 0.7, w: 8, h: 0.3, objectName: "!!eyebrow" });
  T(s, "Detecting\nmarket regimes", { x: M, y: 1.3, w: 10, h: 2.6, fontFace: HEAD, fontSize: 66, color: P.ink, lineSpacingMultiple: 0.92, objectName: "!!title" });
  T(s, "A trader that reconciles, a pipeline you can replay, and the methods on top.", { x: M, y: 4.0, w: 11.5, h: 0.5, fontFace: LIGHT, fontSize: 20, color: P.dim });
  T(s, "Kushal Suvan Jenamani", { x: M, y: 4.6, w: 8, h: 0.4, fontFace: HEAD, fontSize: 18, color: P.ink });
  mono(s, "IMT2022057  ·  INSTRUCTOR: PROF. VIVEK YADAV  ·  GITHUB.COM/KUSHALSUVAN/DETECTING-MARKET-REGIMES", { x: M, y: 5.02, w: 11.5, h: 0.28, fontSize: 10, hyperlink: { url: "https://github.com/KushalSuvan/detecting-market-regimes" } });
  barcode(s, 6.55, 1.25);
  const yr = (y) => M + ((y - 2007.5) * 12) * (CW / BARCODE.length);
  for (const y of [2008, 2012, 2016, 2020, 2024]) mono(s, String(y), { x: yr(y) - 0.3, y: 6.65, w: 0.6, h: 0.25, fontSize: 9, color: P.faint, align: "center" });
  mono(s, "P(TURBULENT)  ·  SPY  ·  MONTHLY", { x: W - M - 4, y: 6.95, w: 4, h: 0.25, fontSize: 9, color: P.faint, align: "right" });
  s.addNotes("The strip along the bottom is the whole story in one line: the HMM's probability of a turbulent regime for SPY, month by month since 2007. The bright spikes are 2008, 2011, 2020 and 2022.");

  s = agenda(0);
  barcode(s, 7.05, 0.32, 0.03);
  s.addNotes("Three parts. The trader and the pipeline share one hard problem, keeping an order book you can trust, so we start there. Then the pipeline as a piece of data engineering, and finally the regime-detection methods.");

  // =====================================================================
  // 01 Reconciliation
  // =====================================================================
  newSection("01 Reconciliation");
  const E1 = "01  ·  RECONCILIATION";
  divider(1, "Reconciliation", "Before you trade on an order book, you have to know the book is right.");

  // --- what Binance sends (2-step build)
  const diffLines = [
    { t: "{" },
    { t: '  "e": "depthUpdate",' },
    { t: '  "E": 1796826359614,', c: P.dim },
    { t: '  "s": "BTCUSDT",' },
    { t: '  "U": 104978293192,', c: P.amber },
    { t: '  "u": 104978293228,', c: P.amber },
    { t: '  "b": [["49515.04", "1.45626"],' },
    { t: '        ["44563.00", "0.00000"]],', c: P.teal },
    { t: '  "a": [["49515.05", "0.82038"], ...]' },
    { t: "}" },
  ];
  const snapLines = [
    { t: "GET /api/v3/depth?limit=5000", c: P.dim },
    { t: "{" },
    { t: '  "lastUpdateId": 104978331166,', c: P.amber },
    { t: '  "bids": [["49534.51", "0.03238"], ...],' },
    { t: '  "asks": [["49534.52", "1.78438"], ...]' },
    { t: "}" },
  ];
  const codeBlock = (s, ls, x, y, w, h, name, size = 14) => {
    rect(s, x, y, w, h, P.panel, { line: { color: P.line, width: 0.75 }, objectName: `!!${name}` });
    T(s, ls.map((l, i) => ({ text: l.t, options: { color: l.c ?? P.ink, breakLine: i < ls.length - 1 } })),
      { x: x + 0.35, y: y + 0.3, w: w - 0.6, h: h - 0.5, fontFace: MONO, fontSize: size, lineSpacingMultiple: 1.15, objectName: `!!${name}-t` });
  };
  const sendsNotes = "This is what the exchange gives you. Over the WebSocket, every 100 milliseconds, a diff: the price levels that changed, with absolute quantities, and a zero meaning the level is gone. Each diff covers a range of update IDs, U to u. Over REST you can ask for a snapshot of the whole book, up to 5,000 levels a side, stamped with lastUpdateId. Two different channels, two different shapes of data.";
  for (const step of [0, 1]) {
    s = slide({ dur: 1200 });
    eyebrow(s, E1);
    title(s, "What Binance actually sends");
    mono(s, "WEBSOCKET  ·  A DIFF EVERY 100 MS", { x: M, y: 1.95, w: 6, h: 0.3, objectName: "!!ws-l" });
    codeBlock(s, diffLines, M, 2.35, 6.0, 4.0, "diff");
    const sx = step ? 7.25 : W + 0.4;
    mono(s, "REST  ·  A SNAPSHOT, ON REQUEST", { x: sx, y: 1.95, w: 5.3, h: 0.3, objectName: "!!rest-l" });
    codeBlock(s, snapLines, sx, 2.35, 5.28, 2.35, "snap", 13);
    if (!step) {
      const ann = [
        ["U … u", P.amber, "The range of update IDs this diff covers. The only thing that says where it belongs."],
        ['qty "0"', P.teal, "Quantities are absolute. Zero deletes the price level."],
        ["prices as text", P.dim, "Decimal strings, so the book can stay exact."],
      ];
      ann.forEach(([k, c, b], i) => {
        const y = 2.45 + i * 1.3;
        rule(s, 7.25, y, 5.28);
        mono(s, k.toUpperCase(), { x: 7.25, y: y + 0.15, w: 5, h: 0.3, color: c });
        T(s, b, { x: 7.25, y: y + 0.48, w: 5.1, h: 0.75, fontSize: 16, color: P.ink });
      });
      s.addNotes(sendsNotes);
    } else {
      rect(s, 7.25, 5.05, 0.6, 0.04, P.amber);
      T(s, "Diffs carry changes. The snapshot carries state. Everything rests on lining the two up.",
        { x: 7.25, y: 5.25, w: 5.28, h: 1.1, fontFace: HEAD, fontSize: 20, color: P.ink });
      s.addNotes("And the snapshot: the whole book, stamped with a single ID.");
    }
  }

  // --- challenges
  s = slide();
  eyebrow(s, E1);
  title(s, "The system design challenges it poses");
  const ch = [
    ["Changes, not state", "A diff means nothing without the book it applies to. You must start from a snapshot."],
    ["Two channels race", "Snapshot by REST, diffs by WebSocket. Neither knows when the other was taken."],
    ["Order is everything", "Skip or reorder one diff and the book is wrong, silently, from then on."],
    ["Connections drop", "Networks blink, and Binance closes every connection after 24 h. Each reconnect is a possible hole."],
    ["Snapshots are costly", "5,000 levels cost 250 request weight. You can't refetch on every doubt."],
    ["Numbers must be exact", "Prices arrive as decimal strings. Floats would drift a book apart over millions of updates."],
  ];
  mono(s, "CORRECTNESS", { x: M, y: 1.85, w: 4, h: 0.3, color: P.amber });
  mono(s, "OPERATIONS", { x: M, y: 4.25, w: 4, h: 0.3 });
  ch.forEach(([h, b], i) => {
    const x = M + (i % 3) * 3.95, y = 2.25 + Math.floor(i / 3) * 2.4;
    rule(s, x, y, 3.6, i < 3 ? P.dim : P.line);
    mono(s, String(i + 1).padStart(2, "0"), { x, y: y + 0.18, w: 0.6, h: 0.3, color: i < 3 ? P.amber : P.faint });
    T(s, h, { x, y: y + 0.5, w: 3.6, h: 0.5, fontFace: HEAD, fontSize: 22, color: P.ink });
    T(s, b, { x, y: y + 1.05, w: 3.45, h: 1.1, fontSize: 15 });
  });
  s.addNotes("Six problems fall out of that. The first three are about correctness: diffs are relative, the two channels race, and order matters absolutely. The last three are operational: connections drop, snapshots are expensive, and the numbers must stay exact.");

  // --- consistent book: 6-step animatic
  const stepsB = [
    ["Open the stream, buffer the diffs", "before asking for anything else"],
    ["Take a REST snapshot", "its lastUpdateId is L"],
    ["Drop buffered diffs with u ≤ L", "they are already inside the snapshot"],
    ["First diff must satisfy U ≤ L+1 ≤ u", "it bridges the snapshot"],
    ["Every next diff: U = previous u + 1", "no hole, no overlap"],
    ["Broken? The book is invalid: resync", "fresh snapshot, start again"],
  ];
  const caps = [
    "Diffs arrive and wait in a buffer.",
    "The snapshot fixes one point in the ID sequence: L.",
    "Anything the snapshot already contains is thrown away.",
    "The first diff we apply straddles L+1.",
    "From then on, each diff starts exactly where the last one ended.",
    "A hole means the book is wrong from here on. Take a new snapshot.",
  ];
  const bx0 = 7.1, bw = 0.78, bg = 0.08, by = 3.95, bh = 0.55, axisY = by + bh + 0.12;
  const bX = (i) => bx0 + i * (bw + bg);
  const Lx = bX(2) + 0.32;
  for (let k = 0; k < 6; k++) {
    s = slide({ dur: 1100 });
    eyebrow(s, E1);
    title(s, "Fetching a consistent order book");
    stepsB.forEach(([h, sub], i) => {
      const y = 1.95 + i * 0.78, cur = i === k, done = i < k;
      mono(s, String(i + 1), { x: M + 0.3, y: y + 0.05, w: 0.4, h: 0.3, fontSize: 12, color: cur ? (k === 5 ? P.red : P.amber) : P.faint });
      T(s, h, { x: M + 0.75, y, w: 5.0, h: 0.38, fontSize: 17, color: cur ? P.ink : done ? P.dim : P.faint });
      T(s, sub, { x: M + 0.75, y: y + 0.37, w: 5.0, h: 0.3, fontSize: 13, color: cur ? P.dim : P.faint });
    });
    rect(s, M, 1.95 + k * 0.78, 0.05, 0.66, k === 5 ? P.red : P.amber, { objectName: "!!marker" });
    // stage
    vrule(s, 6.6, 1.95, 4.65, P.line);
    mono(s, "UPDATE ID  →", { x: W - M - 2.2, y: axisY + 0.1, w: 2.2, h: 0.25, fontSize: 9, color: P.faint, align: "right", objectName: "!!axis-l" });
    rule(s, bx0 - 0.2, axisY, W - M - bx0 + 0.2, P.faint, { objectName: "!!axis" });
    for (let i = 0; i < 6; i++) {
      let x = bX(i), y = by, fill = null, line = P.dim, dash = "solid";
      if (k >= 2 && i < 2) { y = by + 1.05; line = P.faint; dash = "dash"; }
      if (k >= 3 && i === 2) { fill = P.amber; line = P.amber; }
      if (k >= 4 && i > 2) { fill = P.teal; line = P.teal; }
      if (k >= 5 && i === 5) { x += 0.42; fill = null; line = P.red; }
      s.addShape(pres.shapes.RECTANGLE, { x, y, w: bw, h: bh, fill: fill ? { color: fill } : { type: "none" }, line: { color: line, width: 1, dashType: dash }, objectName: `!!d${i}` });
    }
    if (k >= 1) {
      vrule(s, Lx, 2.85, axisY + 0.08 - 2.85, P.ink, { line: { color: P.ink, width: 1.5 }, objectName: "!!snap" });
      mono(s, "SNAPSHOT  ·  L", { x: Lx - 1.5, y: 2.5, w: 3, h: 0.28, color: P.ink, align: "center", objectName: "!!snap-l" });
    }
    if (k >= 2) mono(s, "ALREADY IN THE SNAPSHOT", { x: bX(0), y: by + 1.68, w: 2.6, h: 0.25, fontSize: 9, color: P.faint, objectName: "!!drop-l" });
    if (k >= 3) mono(s, "U ≤ L+1 ≤ u", { x: bX(2) - 0.4, y: by - 0.38, w: bw + 0.8, h: 0.25, fontSize: 10, fill: { color: P.bg }, color: P.amber, align: "center", objectName: "!!bridge-l" });
    if (k === 4) mono(s, "U = PREV u + 1", { x: bX(3), y: by - 0.38, w: 3 * bw + 2 * bg, h: 0.25, fontSize: 10, color: P.teal, align: "center", objectName: "!!chain-l" });
    if (k >= 5) {
      rect(s, bX(5), axisY - 0.05, 0.42 + bg, 0.1, P.red, { objectName: "!!gap" });
      mono(s, "GAP  →  RESYNC", { x: bX(4) + 0.4, y: by - 0.38, w: 2.0, h: 0.25, fontSize: 10, color: P.red, align: "center", objectName: "!!gap-l" });
    }
    T(s, caps[k], { x: 7.1, y: 5.95, w: W - M - 7.1, h: 0.7, fontFace: HEAD, fontSize: 18, italic: true, color: P.ink, objectName: "!!cap" });
    s.addNotes(k === 0
      ? "Binance documents the procedure, and every step matters. Buffer the stream first, then snapshot, so the buffer is guaranteed to overlap the snapshot. Throw away diffs the snapshot already contains. The first diff you apply must straddle lastUpdateId plus one. After that, each diff's first ID must be exactly the previous final ID plus one. Any break means the book is no longer trustworthy and you start again from a fresh snapshot."
      : `Step ${k + 1}: ${stepsB[k][0]}.`);
  }

  // --- how we reconcile
  s = slide();
  eyebrow(s, E1);
  title(s, "How we reconcile: detect, record, re-anchor");
  const rec = [
    ["Ingestor", "LIVE  ·  ALWAYS ON", P.dim, ["Reads only U and u from each frame, never edits it", "On a gap (U ≠ previous u + 1): snapshot at once", "A snapshot every 10 minutes as a fresh anchor"]],
    ["Silver", "BATCH", P.teal, ["Drops duplicate diffs on (symbol, U, u)", "Flags every gap: is_gap", "segment_id for each gap-free stretch; snapshots pinned to the segment they bridge"]],
    ["Gold", "BATCH", P.amber, ["Rebuilds each segment from its own anchor", "Best bid / ask every second, exact decimals", "Crossed-book flag: bid ≥ ask means reconciliation failed"]],
  ];
  rec.forEach(([h, sub, c, items], i) => {
    const x = M + i * 3.95, y = 2.3;
    rect(s, x, y, 3.55, 0.04, c);
    T(s, h, { x, y: y + 0.25, w: 3.5, h: 0.65, fontFace: HEAD, fontSize: 30, color: P.ink });
    mono(s, sub, { x, y: y + 0.95, w: 3.5, h: 0.3, color: c });
    T(s, items.map((t, k) => ({ text: t, options: { breakLine: k < items.length - 1 } })), { x, y: y + 1.55, w: 3.45, h: 3.2, fontSize: 18, color: P.dim, paraSpaceAfter: 18 });
    if (i < 2) mono(s, "→", { x: x + 3.62, y: y + 0.38, w: 0.3, h: 0.4, fontSize: 18, color: P.faint, charSpacing: 0 });
  });
  s.addNotes("We split the procedure across the system. The ingestor is deliberately dumb: it stores every frame untouched, peeks only at the update IDs, and takes a snapshot the moment it sees a gap, plus one every ten minutes. Silver turns the stream into gap-free segments and pins each snapshot to the segment it bridges. Gold replays each segment from its anchor. A crossed book in gold is our alarm that reconciliation went wrong.");

  statement(E1, "Gaps are data, not secrets.", "Nothing is silently filled. Every hole is recorded, and the book restarts from a snapshot that provably bridges it.");

  // --- other venues
  s = slide();
  eyebrow(s, E1);
  title(s, "The same pattern on other exchanges");
  const hb = { type: "solid", pt: 0.75, color: P.line }, nb = { type: "none" };
  const hdr = (t) => ({ text: t.toUpperCase(), options: { fontFace: MONO, fontSize: 10, color: P.dim, charSpacing: 2, border: [nb, nb, { type: "solid", pt: 0.75, color: P.dim }, nb] } });
  const cell = (t, o = {}) => ({ text: t, options: { fontSize: 15, color: P.dim, border: [nb, nb, hb, nb], ...o } });
  const nm = (t) => cell(t, { fontFace: HEAD, fontSize: 19, color: P.ink });
  s.addTable([
    [hdr("Exchange"), hdr("Snapshot"), hdr("Sequencing"), hdr("Integrity check"), hdr("On a break")],
    [nm("Binance"), cell("REST, lastUpdateId"), cell("next U = previous u + 1"), cell("ID continuity"), cell("new snapshot")],
    [nm("OKX"), cell("first WebSocket message"), cell("prevSeqId = previous seqId"), cell("CRC32 of top levels"), cell("resubscribe")],
    [nm("Bybit"), cell("snapshot on subscribe"), cell("update ID u increases by 1"), cell("ID continuity"), cell("new snapshot")],
    [nm("Kraken"), cell("snapshot on subscribe"), cell("ordered updates"), cell("CRC32 of top 10"), cell("resubscribe")],
  ], { x: M, y: 1.95, w: CW, colW: [1.9, 2.75, 3.15, 2.2, 1.73], rowH: [0.5, 0.7, 0.7, 0.7, 0.7], fontFace: BODY, valign: "middle", margin: [0.04, 0.05, 0.04, 0] });
  rect(s, M, 5.55, 0.6, 0.04, P.amber);
  T(s, "Snapshot, sequenced deltas, gap detection: the shape of every venue's book feed. The ingestor's contract carries over; only the field names change.",
    { x: M, y: 5.75, w: 10.5, h: 0.9, fontFace: HEAD, fontSize: 19, color: P.ink });
  s.addNotes("This isn't Binance-specific. OKX, Bybit and Kraken all send a snapshot followed by sequenced updates; some add a checksum of the top of the book. So the design generalises: store raw, check the sequence, re-anchor on a break.");

  // --- trader
  s = slide();
  eyebrow(s, E1);
  title(s, "The trader trusts the exchange, not its memory");
  const tsteps = ["Closed bars", "Strategy", "Orders", "Guards", "Exchange", "Verify"];
  const tsw = CW / 6;
  tsteps.forEach((h, i) => {
    const x = M + i * tsw;
    s.addShape(pres.shapes.OVAL, { x, y: 2.08, w: 0.12, h: 0.12, fill: { color: i === 5 ? P.amber : P.dim }, line: { type: "none" } });
    if (i < 5) rule(s, x + 0.2, 2.14, tsw - 0.3, P.line);
    T(s, h, { x, y: 2.35, w: tsw - 0.1, h: 0.45, fontFace: HEAD, fontSize: 20, color: i === 5 ? P.amber : P.ink });
  });
  const tr = [
    ["Orders from the real balance", "Every cycle reads balances from the exchange. After a crash, whatever already happened is simply accounted for."],
    ["Once per bar", "The bar a decision was made on is saved. Running the same cycle twice does nothing the second time."],
    ["Deterministic order IDs", "Client order IDs come from strategy, bar time and asset, so a retried order is recognised."],
    ["Verify, or halt", "After trading, holdings are checked against the target. Outside tolerance: halt until a human clears it."],
  ];
  tr.forEach(([h, b], i) => {
    const x = M + (i % 2) * 6.0, y = 3.25 + Math.floor(i / 2) * 1.55;
    rule(s, x, y, 5.6, i === 3 ? P.amber : P.line);
    T(s, h, { x, y: y + 0.18, w: 5.6, h: 0.45, fontFace: HEAD, fontSize: 20, color: P.ink });
    T(s, b, { x, y: y + 0.65, w: 5.5, h: 0.8, fontSize: 15 });
  });
  mono(s, "GUARDS  ·  50 USDT MAX ORDER  ·  100 USDT MAX POSITION  ·  10% DRAWDOWN HALT  ·  SIGNALS > 130 MIN REFUSED  ·  25 TESTS", { x: M, y: 6.5, w: CW - 1, h: 0.3, fontSize: 9, charSpacing: 1, color: P.dim });
  s.addNotes("The same idea, applied to the trader's own state: the exchange is the source of truth, not the bot's memory. Orders are always computed from real balances, a cycle runs at most once per bar, order IDs are deterministic, and after trading the bot checks that what it holds matches what it meant to hold, halting if not.");

  // =====================================================================
  // 02 Pipeline
  // =====================================================================
  agenda(2).addNotes("Part two: the pipeline.");
  newSection("02 Pipeline");
  const E2 = "02  ·  PIPELINE";
  divider(2, "Pipeline", "A data pipeline, built on good data-engineering principles.");

  // --- spark vs flink
  s = slide();
  eyebrow(s, E2);
  title(s, "Why Spark, not Flink");
  const sf = [
    ["Spark", "CHOSEN", P.amber, P.ink, ["Replay is just a batch job over bronze", "PySpark is a first-class Python API", "Lakehouse formats, Delta and Parquet, are native", "On Azure, managed Flink is gone: HDInsight on AKS was retired"]],
    ["Flink", "GIVEN UP", P.faint, P.faint, ["True per-event streaming with managed state", "Lower latency, which historical capture doesn't need", "A JVM-first ecosystem for a Python project"]],
  ];
  sf.forEach(([h, tag, c, hc, items], i) => {
    const x = M + i * 6.0;
    mono(s, tag, { x, y: 1.95, w: 3, h: 0.3, color: c });
    T(s, h, { x, y: 2.25, w: 5, h: 1.0, fontFace: HEAD, fontSize: 54, color: hc });
    items.forEach((t, k) => {
      const y = 3.45 + k * 0.55;
      rule(s, x, y, 5.5);
      T(s, t, { x, y: y + 0.12, w: 5.5, h: 0.4, fontSize: 15, color: i ? P.faint : P.dim });
    });
  });
  mono(s, "THE TRADE-OFF", { x: M, y: 5.85, w: 3, h: 0.3, color: P.amber });
  T(s, "Rebuilding the book is sequential and stateful, so it runs as a grouped pandas function per (symbol, segment). The ingestor stays outside Spark, so capture never waits on processing.",
    { x: M, y: 6.15, w: 11.0, h: 0.7, fontSize: 16, color: P.ink });
  s.addNotes("ADR-0001 and 0002. Flink is the textbook choice for streaming, but our need is capture now and refine later, and replaying is just a batch job in Spark. Python is first-class, and Azure no longer offers managed Flink. The cost is that order book reconstruction, which is inherently sequential, runs as a grouped pandas function per segment rather than as true event streaming.");

  // --- architecture (bronze/silver/gold names morph into the next slide)
  s = slide();
  eyebrow(s, E2);
  title(s, "Architecture: capture live, refine on a schedule");
  const arch = [["Binance", "WS + REST", P.dim, null], ["Ingestor", "always on, no Spark", P.dim, null], ["Landing", "gzip per minute", P.dim, null],
                ["Bronze", "raw, append-only", P.bronze, "bronze"], ["Silver", "typed, gaps flagged", P.silver, "silver"], ["Gold", "top of book, 1 s", P.gold, "gold"]];
  const aw = CW / 6, ay = 2.55;
  rule(s, M, ay, CW - aw + 0.12, P.faint);
  arch.forEach(([h, sub, c, key], i) => {
    const x = M + i * aw;
    s.addShape(pres.shapes.OVAL, { x, y: ay - 0.07, w: 0.14, h: 0.14, fill: { color: c }, line: { type: "none" }, objectName: key ? `!!dot-${key}` : undefined });
    T(s, h, { x, y: ay - 0.85, w: aw - 0.1, h: 0.55, fontFace: HEAD, fontSize: 22, color: key ? c : P.ink, objectName: key ? `!!m-${key}` : undefined });
    T(s, sub, { x, y: ay + 0.25, w: aw - 0.15, h: 0.35, fontSize: 13 });
  });
  const span = (x, w, label, c) => {
    rule(s, x, 3.4, w, c);
    vrule(s, x, 3.3, 0.1, c); vrule(s, x + w, 3.3, 0.1, c);
    mono(s, label, { x, y: 3.52, w, h: 0.3, color: c });
  };
  span(M, 2 * aw - 0.2, "PYTHON  ·  DOCKER  ·  ALWAYS ON", P.dim);
  span(M + 3 * aw, 3 * aw - 0.2, "PYSPARK JOBS  ·  EVERY 15 MIN", P.teal);
  mono(s, "MONITORING", { x: M, y: 4.25, w: 3, h: 0.3, color: P.amber });
  T(s, "ingestor metrics + job results (Pushgateway)  →  Prometheus  →  Grafana", { x: M, y: 4.55, w: 10, h: 0.4, fontSize: 16, color: P.ink });
  const pr = [["Bronze is ground truth", "append-only, byte-for-byte"], ["Everything is rebuildable", "silver from bronze, gold from silver"],
              ["Numbers are exact", "DECIMAL(38,18), never floats"], ["Spec-driven", "a constitution, 7 specs, 6 ADRs"]];
  pr.forEach(([h, b], i) => {
    const x = M + i * 2.95;
    rule(s, x, 5.35, 2.7);
    T(s, h, { x, y: 5.5, w: 2.7, h: 0.4, fontFace: HEAD, fontSize: 17, color: P.ink });
    T(s, b, { x, y: 5.92, w: 2.7, h: 0.4, fontSize: 14 });
  });
  s.addNotes("Two halves with a file contract between them. Capture has to be live, so a small Python ingestor runs all the time and only writes files. Refinement can catch up, so Spark runs every 15 minutes. Everything is written down first: a constitution of rules, a spec per component, and an architecture decision record for every real choice.");

  // --- medallion
  s = slide({ dur: 1300 });
  eyebrow(s, E2);
  title(s, "Bronze, silver, gold: never tamper with the raw");
  const med = [
    ["Bronze", "GROUND TRUTH", P.bronze, "bronze", ["Append-only; nothing updated or deleted", "Payload stored byte-for-byte, as a string", "Metadata only in an envelope around it", "Partitioned by hour"]],
    ["Silver", "CLEAN AND CHECKED", P.silver, "silver", ["Typed: prices as DECIMAL(38,18)", "Duplicates dropped", "is_gap and segment_id on every diff", "Snapshots linked to their segment"]],
    ["Gold", "READY TO USE", P.gold, "gold", ["top_of_book_1s: best bid / ask and sizes", "Spread in basis points", "Crossed-book flag", "What models and dashboards read"]],
  ];
  med.forEach(([h, tag, c, key, items], i) => {
    const x = M + i * 3.95, y = 2.0;
    s.addShape(pres.shapes.OVAL, { x, y: y + 0.05, w: 0.14, h: 0.14, fill: { color: c }, line: { type: "none" }, objectName: `!!dot-${key}` });
    T(s, h, { x, y: y + 0.3, w: 3.5, h: 0.9, fontFace: HEAD, fontSize: 44, color: c, objectName: `!!m-${key}` });
    mono(s, tag, { x, y: y + 1.25, w: 3.5, h: 0.3, color: P.dim });
    items.forEach((t, k) => {
      const yy = y + 1.75 + k * 0.62;
      rule(s, x, yy, 3.55);
      T(s, t, { x, y: yy + 0.14, w: 3.55, h: 0.42, fontSize: 15, color: P.dim });
    });
  });
  s.addNotes("This is the Databricks medallion pattern, and the reason for it here is simple: the order book cannot be re-downloaded. Bronze keeps exactly what Binance sent, so every downstream table can be rebuilt. If silver or gold has a bug, we fix the code and replay; we never edit data.");

  statement(E2, "Raw is the only truth we can replay.", "Market data not captured live is gone for good. Fixing a bug means changing code and replaying from bronze, never patching data by hand.");

  // --- azure
  s = slide();
  eyebrow(s, E2);
  title(s, "Deployed with one push to an Azure VM");
  const dep = [["git push", "to main"], ["GitHub Actions", "deploy workflow"], ["rsync to the VM", "data/ left untouched"], ["docker compose up", "only changed services restart"]];
  const dw = CW / 4;
  dep.forEach(([h, sub], i) => {
    const x = M + i * dw;
    mono(s, String(i + 1).padStart(2, "0"), { x, y: 1.95, w: 1, h: 0.3, color: P.amber });
    T(s, h, { x, y: 2.25, w: dw - 0.3, h: 0.45, fontFace: MONO, fontSize: 17, color: P.ink });
    T(s, sub, { x, y: 2.72, w: dw - 0.3, h: 0.35, fontSize: 14 });
    if (i < 3) mono(s, "→", { x: x + dw - 0.45, y: 2.27, w: 0.3, h: 0.4, fontSize: 17, color: P.faint, charSpacing: 0 });
  });
  rule(s, M, 3.45, CW);
  mono(s, "THE VM", { x: M, y: 3.75, w: 3, h: 0.3, color: P.amber });
  const vm = [["Ubuntu, Central India", "Binance blocks US IPs; the student subscription limits regions"], ["B2s, 2 vCPU / 4 GB", "Spark wants about 2 GB"], ["Created by one script", "cloud-init installs Docker on first boot"]];
  vm.forEach(([h, b], i) => {
    const y = 4.15 + i * 0.82;
    T(s, h, { x: M, y, w: 5.2, h: 0.38, fontFace: HEAD, fontSize: 19, color: P.ink });
    T(s, b, { x: M, y: y + 0.38, w: 5.2, h: 0.35, fontSize: 14 });
  });
  mono(s, "FIVE CONTAINERS, ONE COMPOSE FILE", { x: 6.8, y: 3.75, w: 5, h: 0.3, color: P.amber });
  const cons = [["ingestor", "captures the book, exposes metrics"], ["lakehouse", "bronze → silver → gold every 15 min"], ["pushgateway", "receives each job's result"], ["prometheus", "stores metrics for 30 days"], ["grafana", "the dashboard, port 3000"]];
  cons.forEach(([nme, d], i) => {
    const y = 4.15 + i * 0.5;
    if (i) rule(s, 6.8, y - 0.05, W - M - 6.8);
    T(s, nme, { x: 6.8, y, w: 1.9, h: 0.42, fontFace: MONO, fontSize: 14, color: P.ink, valign: "middle" });
    T(s, d, { x: 8.75, y, w: 3.8, h: 0.42, fontSize: 14, valign: "middle" });
  });
  s.addNotes("Deployment is deliberately minimal: one VM running docker compose, updated by GitHub Actions on every push. The lake on the VM is never touched by a deploy. Central India because Binance blocks US addresses and the student subscription restricts regions; a B2s because Spark needs about two gigabytes.");

  // --- storage
  s = slide();
  eyebrow(s, E2);
  title(s, "How the storage is arranged");
  codeBlock(s, [
    { t: "data/", c: P.ink },
    { t: "├─ landing/binance_spot/", c: P.dim },
    { t: "│    date=2026-12-09/", c: P.dim },
    { t: "│      1426_21384f9c.jsonl.gz", c: P.amber },
    { t: "├─ bronze/depth/", c: P.bronze },
    { t: "│    hour=2026-12-09T14/  *.parquet", c: P.dim },
    { t: "├─ silver/diffs/          *.parquet", c: P.silver },
    { t: "├─ silver/snapshots/      *.parquet", c: P.silver },
    { t: "└─ gold/top_of_book_1s/   *.parquet", c: P.gold },
  ], M, 1.95, 6.2, 4.6, "tree", 15);
  const st = [
    ["Landing", "One gzip per minute, named by minute and run ID. Written as .part and renamed when complete, so a reader never sees half a file."],
    ["Bronze", "Loads whatever is in landing, then deletes it: what's still in landing is what's new. Partitioned by hour."],
    ["Silver and gold", "Plain Parquet, rewritten each run. Delta comes back when two jobs share a table."],
    ["Retention", "On the laptop, a rolling window keeps the disk from filling. On cloud storage, keep everything."],
  ];
  st.forEach(([h, b], i) => {
    const y = 1.95 + i * 1.17;
    rule(s, 7.45, y, W - M - 7.45);
    T(s, h, { x: 7.45, y: y + 0.13, w: 5, h: 0.4, fontFace: HEAD, fontSize: 18, color: P.ink });
    T(s, b, { x: 7.45, y: y + 0.5, w: W - M - 7.45, h: 0.65, fontSize: 14 });
  });
  s.addNotes("The layout follows the layers. Landing is partitioned by date and holds one file per minute; bronze is partitioned by hour; silver and gold are plain Parquet tables. The design is ready to point at Azure Data Lake Storage with the same relative paths.");

  // --- proof of work (2-step: big numbers, then they make room for Grafana)
  const ps = [["6.97M", "order-book frames stored", P.ink], ["99.79%", "ingestor uptime over the run", P.ink], ["0", "sequence gaps detected", P.amber], ["9 days", "since monitoring began", P.ink]];
  const gh = 5.0, gw = gh * 3200 / 2600;
  for (const step of [0, 1]) {
    s = slide({ dur: 1300 });
    eyebrow(s, E2);
    title(s, "Proof of work: Prometheus has watched it run");
    ps.forEach(([big, label, c], i) => {
      if (!step) stat(s, [M, 3.85, 7.15, 9.75][i], 2.9, [2.9, 3.2, 2.5, 2.8][i], big, label, { size: 60, color: c, name: `ps${i}`, lsize: 15 });
      else stat(s, M, 1.85 + i * 1.3, 4.3, big, label, { size: 36, color: c, name: `ps${i}`, lsize: 14 });
    });
    s.addImage({ path: IMG.dash, x: step ? W - M - gw : W + 0.3, y: 1.8, w: gw, h: gh, objectName: "!!grafana" });
    if (step) mono(s, "GRAFANA  ·  30 NOV — 9 DEC", { x: W - M - gw, y: 1.8 + gh + 0.08, w: gw, h: 0.25, fontSize: 9, color: P.faint });
    s.addNotes(step
      ? "Live demo: http://localhost:3000/d/pipeline/binance-order-book-pipeline?orgId=1&from=1796053795000&to=now&kiosk"
      : "This is the proof that it runs. Prometheus has scraped the ingestor since 30 November: about seven million frames stored, 99.8 percent uptime while running, and no sequence gaps. When Binance dropped the WebSocket on 30 November, the ingestor reconnected 1.25 seconds later and resynced from fresh snapshots.");
  }

  // =====================================================================
  // 03 Methods
  // =====================================================================
  agenda(3).addNotes("Part three: the methods.");
  newSection("03 Methods");
  const E3 = "03  ·  METHODS";
  divider(3, "Methods", "Simple models first, each tested against a strong baseline, then run live.", { backdrop: IMG.obsBack });

  // --- problem
  s = slide();
  eyebrow(s, E3);
  title(s, "Markets switch regimes, and a fixed strategy doesn't notice");
  T(s, "Volatility clusters: long calm stretches, short turbulent ones.", { x: M, y: 2.0, w: 5.6, h: 1.3, fontFace: HEAD, fontSize: 26, color: P.ink });
  T(s, "A rule tuned in one regime behaves differently in the other.", { x: M, y: 3.35, w: 5.4, h: 0.8, fontSize: 16 });
  mono(s, "GOAL", { x: M, y: 4.35, w: 3, h: 0.3, color: P.amber });
  T(s, "Detect the current regime causally, using only data available at that moment, and measure whether it tells us anything the market hasn't already priced.",
    { x: M, y: 4.65, w: 5.4, h: 1.5, fontSize: 16, color: P.ink });
  [["CALM", "13%", "116", P.teal], ["TURBULENT", "39%", "35", P.amber]].forEach(([nme, v1, v2, c], i) => {
    const x = 7.3 + i * 2.75;
    rect(s, x, 2.05, 2.4, 0.04, c);
    mono(s, nme, { x, y: 2.25, w: 2.4, h: 0.3, color: c });
    stat(s, x, 2.6, 2.4, v1, "annual volatility", { size: 54, color: c });
    stat(s, x, 4.3, 2.4, v2, "trading days, typical stay", { size: 54, color: c });
  });
  mono(s, "2-STATE HMM ON SPY DAILY RETURNS, FIT 2008–2015", { x: 7.3, y: 6.3, w: 5.3, h: 0.25, fontSize: 9, color: P.faint });
  s.addNotes("Regimes are real and persistent: the HMM finds a calm regime at 13% annual volatility lasting about 116 trading days, and a turbulent one at 39% lasting about 35. The question is whether knowing the regime helps.");

  // --- harness
  s = slide();
  eyebrow(s, E3);
  title(s, "Every method faces the same honest test");
  const rows = [
    ["TARGET", "Next-21-day SPY realized volatility. Forecastable, so regime information should show up here first."],
    ["BASELINE", "HAR (realized vol over a week, month, quarter) plus log VIX."],
    ["SPLIT", "Fit on 2007–2015, test on 2016–2026, with a purge gap at the boundary."],
    ["SCORING", "Out-of-sample R², and Diebold–Mariano tests with Newey–West errors."],
    ["SANITY FIRST", "Each method must recover regimes planted in synthetic data."],
  ];
  rows.forEach(([h, b], i) => {
    const y = 1.95 + i * 0.9;
    rule(s, M, y, 6.9);
    mono(s, h, { x: M, y: y + 0.2, w: 1.9, h: 0.3, color: P.dim });
    T(s, b, { x: M + 2.0, y: y + 0.15, w: 4.9, h: 0.7, fontSize: 15, color: P.ink });
  });
  mono(s, "OUT-OF-SAMPLE R²", { x: 8.6, y: 1.95, w: 4, h: 0.3, color: P.amber });
  stat(s, 8.6, 2.3, 1.7, "0.34", "HAR alone", { size: 54, color: P.faint });
  mono(s, "→", { x: 10.25, y: 2.75, w: 0.5, h: 0.5, fontSize: 22, color: P.faint, charSpacing: 0 });
  stat(s, 10.85, 2.3, 1.7, "0.48", "HAR + VIX", { size: 54, color: P.amber });
  T(s, "The options market already prices much of the regime. That is the wall every method has to climb.",
    { x: 8.6, y: 4.3, w: 3.9, h: 1.5, fontFace: HEAD, fontSize: 19, italic: true, color: P.ink });
  s.addNotes("The target is next-month volatility; the baseline includes VIX, which already lifts R-squared from 0.34 to 0.48. Every method is first checked on synthetic data with known regimes, then tested out of sample with proper significance tests.");

  // --- the data
  s = slide();
  eyebrow(s, E3);
  title(s, "The data: seven daily series, two of them used for real");
  mono(s, "YAHOO FINANCE  ·  APR 2007 – DEC 2026  ·  4,943 DAYS", { x: M, y: 1.75, w: 5.6, h: 0.3, color: P.amber });
  const tick = [["SPY", "S&P 500 ETF", "returns every method sees; the target", P.ink], ["VIX", "implied 30-day S&P 500 vol", "the baseline", P.ink],
                ["TLT · HYG", "Treasuries · high-yield credit", "synthetic market only", P.faint], ["QQQ · GLD · UUP", "Nasdaq · gold · dollar", "synthetic market only", P.faint]];
  tick.forEach(([tk, what, use, c], i) => {
    const y = 2.2 + i * 0.62;
    rule(s, M, y, 5.6);
    T(s, tk, { x: M, y: y + 0.12, w: 1.75, h: 0.4, fontFace: MONO, fontSize: 13, color: c });
    T(s, what, { x: M + 1.8, y: y + 0.1, w: 1.95, h: 0.45, fontSize: 12, color: c === P.ink ? P.dim : P.faint });
    T(s, use, { x: M + 3.8, y: y + 0.1, w: 1.8, h: 0.45, fontSize: 12, color: c });
  });
  T(s, "HYG starts trading in April 2007, so that is where the sample starts. The synthetic market simulates all seven, with 4 planted regimes (calm bull, choppy, crisis, inflation) as ground truth.",
    { x: M, y: 4.85, w: 5.6, h: 1.3, fontSize: 13 });
  const vx = 7.05, vw = W - M - vx;
  mono(s, "THE VARIABLES  ·  ssir/features.py", { x: vx, y: 1.75, w: vw, h: 0.3, color: P.amber });
  const vars = [["r", "SPY daily log return, ln(Pₜ / Pₜ₋₁)", "input to both methods"], ["lrv_5 · 22 · 66", "log realized vol, last week · month · quarter", "HAR baseline"],
                ["lvix", "log VIX close", "baseline"], ["y", "log realized vol over the NEXT 21 days", "target"]];
  vars.forEach(([v, d, role], i) => {
    const y = 2.2 + i * 0.62;
    rule(s, vx, y, vw);
    T(s, v, { x: vx, y: y + 0.12, w: 1.6, h: 0.4, fontFace: MONO, fontSize: 13, color: i === 3 ? P.amber : P.ink });
    T(s, d, { x: vx + 1.65, y: y + 0.1, w: 2.5, h: 0.45, fontSize: 12 });
    T(s, role, { x: vx + 4.2, y: y + 0.1, w: vw - 4.2, h: 0.45, fontSize: 12, color: P.ink });
  });
  const sp = [["2,133", "days the HMM is fit on\n16 Jul 2007 – 31 Dec 2015"], ["1,839", "regression training days\nAug 2008 – Dec 2015, purged"], ["2,723", "test days\n4 Jan 2016 – 30 Oct 2026"]];
  sp.forEach(([big, l], i) => stat(s, vx + i * (vw / 3), 4.8, vw / 3 - 0.1, big, l, { size: 30, lsize: 11, color: i === 2 ? P.amber : P.ink }));
  s.addNotes("Only SPY and VIX enter the real-data tests. Every feature uses data up to day t only; the target is next-month realized volatility. The HMM is fit on 2007 to 2015, and the regressions are trained to December 2015 with the last 21 days purged, then scored on 2,723 test days.");

  // --- the four methods
  const method = (i, ttl, intuition, how, stats, img, cap, notes, extra) => {
    const s = slide();
    eyebrow(s, E3);
    mono(s, `METHOD ${i} / 2`, { x: W - M - 3, y: 0.5, w: 3, h: 0.3, align: "right", color: P.amber, objectName: "!!mcount" });
    title(s, ttl);
    mono(s, "INTUITION", { x: M, y: 1.95, w: 3, h: 0.3, color: P.amber });
    T(s, intuition, { x: M, y: 2.28, w: 4.3, h: 1.9, fontFace: HEAD, fontSize: 19, italic: true, color: P.ink });
    mono(s, "HOW", { x: M, y: 4.3, w: 3, h: 0.3 });
    T(s, how, { x: M, y: 4.62, w: 4.3, h: 2.1, fontSize: 14 });
    const ix = 5.6, iw = W - M - ix;
    if (img) {
      const [path, aspect] = img, h = Math.min(iw / aspect, 3.15), w = h * aspect;
      s.addImage({ path, x: ix + (iw - w), y: 1.85, w, h });
      mono(s, cap, { x: ix, y: 1.9 + h, w: iw, h: 0.25, fontSize: 9, color: P.faint, charSpacing: 1 });
    } else extra(s, ix, 1.95, iw);
    stats.forEach(([big, label, c], k) => {
      const x = ix + k * (iw / 2 + 0.1);
      rule(s, x, 5.35, iw / 2 - 0.2);
      stat(s, x, 5.45, iw / 2 - 0.3, big, label, { size: 34, color: c, lsize: 13 });
    });
    s.addNotes(notes);
  };

  method(1, "HMM: a hidden calm or turbulent mood",
    "The market drifts between two hidden moods, each a bell curve for returns. We read off how likely it is that we're in the turbulent one.",
    "2-state Gaussian HMM, fitted by EM. P(turbulent) is filtered with the forward algorithm only: it never sees the future (no smoothing, no Viterbi).",
    [["0.97", "AUC detecting planted crises (synthetic)", P.teal], ["−0.002", "R² change over HAR + VIX: nothing added", P.amber]],
    IMG.hmm, "SPY AND FILTERED P(TURBULENT)  ·  DASHED: TEST PERIOD  ·  CORR WITH LOG VIX 0.75",
    "The HMM passes its sanity check easily, and its turbulent periods line up with 2008, 2011, 2020 and 2022. But its probability correlates 0.75 with VIX, and adding it changes R-squared by minus 0.002.");

  // --- HMM: how it was fit and read
  s = slide();
  eyebrow(s, E3);
  mono(s, "METHOD 1 / 2  ·  DETAIL", { x: W - M - 3, y: 0.5, w: 3, h: 0.3, align: "right", color: P.amber, objectName: "!!mcount" });
  title(s, "HMM: fit on returns only, read with the forward filter");
  const steps = [["INPUT", "One number a day: 100 × SPY log return. Nothing else."], ["SAMPLE", "16 Jul 2007 – 31 Dec 2015, 2,133 days. Never sees the test period."],
                 ["FIT", "EM (Baum–Welch): weight each day by state, re-estimate both bell curves and the switching matrix, repeat."],
                 ["8 STARTS", "EM can stall in a poor optimum, so keep the best of 8 random starts."], ["RELABEL", "Sort states by variance: state 1 is always the turbulent one."]];
  steps.forEach(([h, b], i) => {
    const y = 1.85 + i * 0.8;
    rule(s, M, y, 5.7);
    mono(s, h, { x: M, y: y + 0.17, w: 1.3, h: 0.3, color: P.amber });
    T(s, b, { x: M + 1.4, y: y + 0.12, w: 4.3, h: 0.65, fontSize: 13, color: P.ink });
  });
  const rx2 = 7.0, rw2 = W - M - rx2;
  mono(s, "WHAT EM FOUND", { x: rx2, y: 1.85, w: rw2, h: 0.3, color: P.dim });
  const hd = ["", "mean / day", "s.d. / day", "annual vol", "stay prob.", "typical stay"];
  const cw2 = [1.25, 0.95, 0.9, 0.95, 0.9, 0.85];
  let xx = rx2; hd.forEach((h, k) => { mono(s, h.toUpperCase(), { x: xx, y: 2.25, w: cw2[k], h: 0.3, fontSize: 8, charSpacing: 1 }); xx += cw2[k]; });
  const rowAt = (cells, y, c) => { let x = rx2; cells.forEach((v, k) => { T(s, v, { x, y, w: cw2[k], h: 0.35, fontSize: k ? 13 : 15, color: k ? P.ink : c, fontFace: k ? BODY : HEAD }); x += cw2[k]; }); };
  rule(s, rx2, 2.55, rw2); rowAt(["Calm", "+0.07%", "0.82%", "13%", "0.9914", "116 days"], 2.65, P.teal);
  rule(s, rx2, 3.05, rw2); rowAt(["Turbulent", "−0.14%", "2.47%", "39%", "0.9711", "35 days"], 3.15, P.amber);
  rule(s, rx2, 3.55, rw2);
  mono(s, "THE FILTER, ONE DAY  ·  NO LOOK-AHEAD", { x: rx2, y: 3.95, w: rw2, h: 0.3, color: P.dim });
  const fl = [["5%", "yesterday:\nP(turbulent)"], ["5.7%", "after the\nswitching matrix"], ["−3%", "today's return: density\n0.0004 calm vs 0.083 turb."], ["92%", "normalised:\nP(turbulent) today"]];
  const fw = rw2 / 4;
  fl.forEach(([big, l], k) => {
    stat(s, rx2 + k * fw, 4.3, fw - 0.15, big, l, { size: 30, lsize: 11, color: k === 3 ? P.amber : k === 2 ? P.red : P.ink });
    if (k < 3) mono(s, "→", { x: rx2 + k * fw + fw - 0.35, y: 4.45, w: 0.3, h: 0.4, fontSize: 15, color: P.faint, charSpacing: 0 });
  });
  T(s, "hmmlearn's predict_proba is smoothed and peeks at the future, so only this forward step is used.", { x: rx2, y: 6.05, w: rw2, h: 0.5, fontSize: 12, italic: true });
  s.addNotes("The HMM sees one number a day, the SPY return. EM fits two bell curves and a switching matrix on 2007 to 2015, from 8 random starts. Calm is 13 percent annual vol and lasts about 116 days; turbulent is 39 percent and lasts about 35. Each day the forward filter carries yesterday's belief through the matrix and weighs it by how likely today's return is under each curve: one minus-3-percent day takes the belief from 5 to 92 percent. Smoothing would use the future, so it is never used.");

  method(2, "Wasserstein k-means: cluster the shape of returns",
    "Two periods can have the same volatility but differently shaped moves: steady drift, or a few violent days. Cluster the distribution itself.",
    "Sort each trailing 20-day window of returns: that is its empirical distribution. In 1-D, Wasserstein-2 k-means is exactly k-means on sorted windows.",
    [["0.50 vs 0.17", "ARI vs moment k-means on synthetic regimes", P.teal], ["+0.005", "R² over HAR + VIX, not significant after correction", P.amber]],
    IMG.wk, "CLUSTER CENTRES AS SORTED RETURNS (LEFT) AND SHAPE ONLY (RIGHT)",
    "On synthetic data Wasserstein k-means recovers regimes far better than clustering on moments. On real data, shape adds half a point of R-squared, which does not survive a multiple-testing correction.");

  // --- Wasserstein: what was clustered
  s = slide();
  eyebrow(s, E3);
  mono(s, "METHOD 2 / 2  ·  DETAIL", { x: W - M - 3, y: 0.5, w: 3, h: 0.3, align: "right", color: P.amber, objectName: "!!mcount" });
  title(s, "Wasserstein: separate the size of moves from their shape");
  const ws2 = [["WINDOWS", "For every day, the last 20 SPY returns, sorted worst → best. 4,858 windows; 2,114 end by 2015 and are the training set."],
               ["DISTANCE", "In 1-D, W₂ = Euclidean distance between sorted windows. So W₂ k-means is plain k-means on them: exact, not approximate."],
               ["FIT", "k = 3, 20 random starts, on training windows only. Every later window goes to its nearest centroid: causal."]];
  ws2.forEach(([h, b], i) => {
    const y = 1.85 + i * 0.85;
    rule(s, M, y, 5.7);
    mono(s, h, { x: M, y: y + 0.17, w: 1.3, h: 0.3, color: P.amber });
    T(s, b, { x: M + 1.4, y: y + 0.12, w: 4.3, h: 0.7, fontSize: 13, color: P.ink });
  });
  mono(s, "THREE VARIANTS", { x: M, y: 4.55, w: 5, h: 0.3, color: P.dim });
  [["wk_raw", "sorted returns as they are", "→ clusters = vol levels: 12% · 29% · 77%"], ["wk_shape", "each window ÷ its own s.d.", "→ clusters = shape only"], ["moment_km", "mean, s.d., skew, kurtosis", "→ the paper's baseline"]].forEach(([v, d, r], i) => {
    const y = 4.9 + i * 0.52;
    T(s, v, { x: M, y, w: 1.35, h: 0.4, fontFace: MONO, fontSize: 12, color: P.ink });
    T(s, d, { x: M + 1.4, y, w: 2.2, h: 0.4, fontSize: 12 });
    T(s, r, { x: M + 3.6, y, w: 2.3, h: 0.45, fontSize: 11, color: i === 1 ? P.teal : P.dim });
  });
  const rx3 = 7.0, rw3 = W - M - rx3;
  mono(s, "SHAPE CLUSTERS, REAL DATA  ·  SAME VOL, DIFFERENT SHAPE", { x: rx3, y: 1.85, w: rw3, h: 0.3, color: P.dim });
  [["", "skew", "kurtosis", "share"]].concat([["Left-skewed", "−0.73", "3.9", "34%"], ["Symmetric", "−0.12", "2.2", "36%"], ["Right-skewed", "+0.55", "3.5", "30%"]]).forEach((r, i) => {
    const y = 2.2 + i * 0.45, cws = [2.0, 1.2, 1.2, 1.1];
    let x = rx3;
    if (i) rule(s, rx3, y - 0.04, rw3);
    r.forEach((c, k) => { (i ? T : mono)(s, i ? c : c.toUpperCase(), { x, y: y + 0.04, w: cws[k], h: 0.35, fontSize: i ? (k ? 13 : 15) : 8, fontFace: i ? (k ? BODY : HEAD) : MONO, color: i ? (k ? P.ink : [P.amber, P.dim, P.teal][i - 1]) : P.dim }); x += cws[k]; });
  });
  mono(s, "SYNTHETIC SANITY CHECK  ·  ARI VS PLANTED REGIMES", { x: rx3, y: 4.25, w: rw3, h: 0.3, color: P.dim });
  [["0.495", "wk_raw", P.teal], ["0.165", "moment_km", P.ink], ["0.013", "wk_shape: the\nnegative control", P.dim]].forEach(([b2, l, c], k) =>
    stat(s, rx3 + k * (rw3 / 3), 4.55, rw3 / 3 - 0.1, b2, l, { size: 30, lsize: 11, color: c }));
  T(s, "Planted regimes differ only in scale, so shape-only should find nothing, and it doesn't.", { x: rx3, y: 6.15, w: rw3, h: 0.45, fontSize: 12, italic: true });
  s.addNotes("Every day becomes its last 20 returns, sorted. In one dimension Wasserstein-2 distance is just Euclidean distance between sorted vectors, so this is ordinary k-means. Raw windows cluster into volatility levels, which HAR already has. Dividing each window by its own standard deviation removes size and leaves shape: left-skewed, symmetric, right-skewed, at the same volatility. On synthetic data the raw version beats moment clustering 0.50 to 0.17; shape-only scores zero, as it should, because the planted regimes have no shape differences.");

  // --- scorecard (2-step: bars grow from zero)
  const score = [["HMM", -0.002], ["Wasserstein, raw", -0.012], ["Wasserstein, shape", 0.005], ["Skew + kurtosis", 0.005]];
  const verdicts = [["HMM", "finds crises; helps vs HAR alone (+0.036, p = 0.10), adds nothing once VIX is in"], ["Shape", "raw = vol levels, hurts; shape +0.005, not significant after correcting for 4 tests"]];
  const zx = 5.4, sc = 1.1 / 0.01; // inches per R² unit
  for (const step of [0, 1]) {
    s = slide({ dur: 1500 });
    eyebrow(s, E3);
    title(s, "They describe regimes, but none forecasts beyond VIX");
    mono(s, "CHANGE IN OUT-OF-SAMPLE R² WHEN ADDED TO HAR + VIX", { x: M, y: 1.95, w: 7, h: 0.3, color: P.dim });
    for (const g of [-0.02, -0.01, 0.01]) {
      vrule(s, zx + g * sc, 2.45, 3.4, P.line);
      mono(s, (g > 0 ? "+" : "−") + Math.abs(g).toFixed(2), { x: zx + g * sc - 0.4, y: 5.92, w: 0.8, h: 0.25, fontSize: 9, color: P.faint, align: "center", charSpacing: 0 });
    }
    vrule(s, zx, 2.4, 3.5, P.ink, { line: { color: P.ink, width: 1 } });
    mono(s, "0", { x: zx - 0.4, y: 5.92, w: 0.8, h: 0.25, fontSize: 9, color: P.ink, align: "center" });
    score.forEach(([nme, v], i) => {
      const y = 2.65 + i * 0.8;
      T(s, nme, { x: M, y, w: 2.3, h: 0.45, fontFace: HEAD, fontSize: 17, color: P.ink, valign: "middle" });
      const len = step ? Math.abs(v) * sc : 0.01;
      const x = v < 0 ? zx - len : zx;
      rect(s, x, y + 0.06, len, 0.33, v > 0 ? P.teal : P.amber, { objectName: `!!bar${i}` });
      if (step) mono(s, (v > 0 ? "+" : "−") + Math.abs(v).toFixed(3), { x: v < 0 ? x - 0.95 : x + len + 0.1, y: y + 0.08, w: 0.85, h: 0.3, fontSize: 11, color: P.ink, align: v < 0 ? "right" : "left", charSpacing: 0 });
    });
    verdicts.forEach(([m, why], i) => {
      const y = 1.95 + i * 1.55;
      rule(s, 8.4, y, W - M - 8.4);
      T(s, m, { x: 8.4, y: y + 0.12, w: 1.6, h: 0.4, fontFace: HEAD, fontSize: 18, color: P.ink });
      mono(s, i === 1 ? "MOSTLY FALSIFIED" : "FALSIFIED", { x: 10.0, y: y + 0.17, w: 2.5, h: 0.3, color: P.amber });
      T(s, why, { x: 8.4, y: y + 0.55, w: W - M - 8.4, h: 0.9, fontSize: 14 });
    });
    T(s, "Each method describes something real. The forward-looking part is already priced in VIX.",
      { x: 8.4, y: 5.85, w: W - M - 8.4, h: 0.9, fontFace: HEAD, fontSize: 17, italic: true, color: P.ink });
    s.addNotes(step ? "Neither method adds significant forecasting power over HAR plus VIX. Falsifying both hypotheses cleanly is itself the finding: regime labels describe the market well, but the options market has already priced what they say about next month. That is why the next step is a learned embedding." : "Two methods, one test.");
  }

  // --- research direction: KV bounds (1/2): the idea
  s = slide({ dur: 1200 });
  eyebrow(s, E3 + "  ·  RESEARCH DIRECTION");
  title(s, "Next: learn the regime instead of specifying it");
  T(s, "The HMM says a regime is a bell curve; Wasserstein says it is a 20-day histogram. We want an encoder that learns it: whatever about the past is needed to predict what comes next.",
    { x: M, y: 1.75, w: 11.2, h: 0.8, fontSize: 16, color: P.ink });
  const chain = [["BERT", "mask part of the input,\nlearn to recover it"], ["MLM for\ntime series", "mask spans of\na series"], ["Mask = remove a span", "of an autoregressive\nprocess"], ["= Compaction", "in language models:\nspan → summary"], ["Summary KV", "is the embedding"]];
  const cbw = 2.0, cg = (CW - 5 * cbw) / 4;
  chain.forEach(([h, sub], i) => {
    const bx = M + i * (cbw + cg), hot = i >= 2;
    s.addShape(pres.shapes.RECTANGLE, { x: bx, y: 2.95, w: cbw, h: 1.75, fill: { color: P.panel }, line: { color: i === 4 ? P.teal : hot ? P.amber : P.line, width: 0.75 } });
    T(s, h, { x: bx + 0.12, y: 3.1, w: cbw - 0.24, h: 0.75, fontFace: HEAD, fontSize: 17, color: i === 4 ? P.teal : P.ink, align: "center", valign: "middle" });
    T(s, sub, { x: bx + 0.12, y: 3.9, w: cbw - 0.24, h: 0.7, fontSize: 12, align: "center" });
    if (i < 4) s.addShape(pres.shapes.LINE, { x: bx + cbw + 0.06, y: 3.82, w: cg - 0.12, h: 0, line: { color: P.faint, width: 1, endArrowType: "triangle" } });
  });
  mono(s, "THE STEP WE ADD", { x: M + 2 * (cbw + cg), y: 4.85, w: 6, h: 0.3, color: P.amber });
  rule(s, M, 5.45, CW);
  mono(s, "NOVELTY", { x: M, y: 5.65, w: 2, h: 0.3, color: P.teal });
  T(s, "To our knowledge, treating masked-span modelling of a time series as context compaction, and using the compacted KV state as the representation, has not been done in the time-series domain. We import it from compaction and summarisation methods for language models.",
    { x: M + 1.8, y: 5.6, w: CW - 1.8, h: 1.0, fontSize: 15, color: P.ink });
  s.addNotes("Both methods so far are specified by hand. The goal is a learned regime embedding. BERT learns by masking and recovering; masked modelling has been carried to time series. Our step: a return series is autoregressive, so masking a span means removing part of the history and asking whether the future is still predictable. Language models already do exactly this, and call it compaction: replace a span with a summary and continue. If the continuation survives, the summary's key-value cache holds what mattered, so it is an embedding. As far as we know this hasn't been done for time series.");

  // --- research direction: KV bounds (2/2): the experiment
  s = slide({ dur: 1200 });
  eyebrow(s, E3 + "  ·  RESEARCH DIRECTION");
  title(s, "KV bounds: does the summary still carry the inference?");
  mono(s, "TESTED FIRST IN NATURAL LANGUAGE, WHERE COMPACTION IS BEST UNDERSTOOD", { x: M, y: 1.75, w: 10, h: 0.3, color: P.dim });
  const tk = (x, y, c, fill) => s.addShape(pres.shapes.RECTANGLE, { x, y, w: 0.42, h: 0.42, fill: { color: fill || P.bg }, line: { color: c, width: 0.75 } });
  mono(s, "ORIGINAL CONTEXT  ·  KV CACHE", { x: M, y: 2.2, w: 5, h: 0.3, fontSize: 9 });
  for (let i = 0; i < 12; i++) tk(M + i * 0.5, 2.55, i >= 3 && i <= 8 ? P.amber : P.faint, i >= 3 && i <= 8 ? "2A2116" : null);
  s.addShape(pres.shapes.RECTANGLE, { x: M + 6.15, y: 2.55, w: 1.3, h: 0.42, fill: { color: P.bg }, line: { color: P.dim, width: 0.75 } });
  T(s, "question", { x: M + 6.15, y: 2.55, w: 1.3, h: 0.42, fontSize: 12, color: P.ink, align: "center", valign: "middle" });
  T(s, "span the question depends on", { x: M + 1.5, y: 3.02, w: 3, h: 0.3, fontSize: 11, color: P.amber, align: "center" });
  s.addShape(pres.shapes.LINE, { x: M + 2.95, y: 3.38, w: 0, h: 0.5, line: { color: P.faint, width: 1, endArrowType: "triangle" } });
  T(s, "replace the span's KV with the KV of its summary", { x: M + 3.15, y: 3.45, w: 4.5, h: 0.35, fontSize: 12 });
  mono(s, "COMPACTED", { x: M, y: 3.95, w: 5, h: 0.3, fontSize: 9 });
  let kx = M;
  for (let i = 0; i < 8; i++) { const sm = i === 3 || i === 4; tk(kx, 4.3, sm ? P.teal : P.faint, sm ? "12282A" : null); kx += 0.5; }
  s.addShape(pres.shapes.RECTANGLE, { x: kx + 0.15, y: 4.3, w: 1.3, h: 0.42, fill: { color: P.bg }, line: { color: P.dim, width: 0.75 } });
  T(s, "question", { x: kx + 0.15, y: 4.3, w: 1.3, h: 0.42, fontSize: 12, color: P.ink, align: "center", valign: "middle" });
  s.addShape(pres.shapes.LINE, { x: kx + 1.5, y: 4.51, w: 0.4, h: 0, line: { color: P.faint, width: 1, endArrowType: "triangle" } });
  T(s, "inference\nstill holds?", { x: kx + 2.0, y: 4.22, w: 1.6, h: 0.6, fontFace: HEAD, fontSize: 15, color: P.ink });
  T(s, "summary", { x: M + 1.5, y: 4.77, w: 1, h: 0.3, fontSize: 11, color: P.teal, align: "center" });
  T(s, "KV bounds compare the summary's keys with the span's: under-cover = information lost; over-cover = claims more than the span held.",
    { x: M, y: 5.35, w: 7.4, h: 0.7, fontSize: 13 });
  const kx2 = 9.0, kw2 = W - M - kx2;
  mono(s, "RESULT", { x: kx2, y: 2.2, w: 3, h: 0.3, color: P.amber });
  stat(s, kx2, 2.5, kw2, "0.67", "AUROC: telling whether the summary KV still supports the inference. Above chance, too weak to rely on.", { size: 60, color: P.amber, lsize: 13 });
  rule(s, kx2, 4.55, kw2);
  mono(s, "WHY IT FAILED IN LANGUAGE", { x: kx2, y: 4.7, w: kw2, h: 0.3, color: P.dim });
  T(s, "A span of text holds many independent facts; no short summary keeps all of them. A span of returns is mostly its vol level and shape, so compaction should be far easier to bound. Next: the time-series version.",
    { x: kx2, y: 5.0, w: kw2, h: 1.6, fontSize: 13, color: P.ink });
  s.addNotes("The experiment: give a language model a context and a question that depends on one span. Replace that span's key-value entries with those of a summary, and ask whether the model can still make the inference. The KV bounds compare the summary's keys with the original span's. They separated success from failure with AUROC 0.67: better than chance, not good enough. Language is the harder domain, since a paragraph can carry many independent facts. Returns are much lower-dimensional, which is why we expect it to work better on time series, and that is the next experiment.");

  // --- observatory: full bleed
  s = slide({ bare: true, dur: 1400 });
  s.addImage({ path: IMG.obsFull, x: 0, y: 0, w: W, h: H });
  mono(s, E3 + "  ·  LIVE  ·  BTC, 3 DEC 2026, 12:00 UTC", { x: M, y: 4.55, w: 9, h: 0.3, objectName: "!!eyebrow" });
  T(s, "The regime observatory", { x: M, y: 4.85, w: 9, h: 0.75, fontFace: HEAD, fontSize: 32, color: P.ink, objectName: "!!title" });
  const ob = [["Same methods, live", "HMM and Wasserstein shapes, plus vol, return and drawdown, on Binance bars: 10 s, 1 m, 1 h."],
              ["Causal by construction", "Models refit only on past data. A bar gets the same numbers live or in replay, and that is tested."],
              ["One representation", "Each bar is a particle at its 9 method outputs, in one fixed frame. Close means similar."]];
  ob.forEach(([h, b], i) => {
    const x = M + i * 3.95;
    rule(s, x, 5.75, 3.55, P.dim);
    T(s, h, { x, y: 5.88, w: 3.55, h: 0.4, fontFace: HEAD, fontSize: 18, color: P.ink });
    T(s, b, { x, y: 6.3, w: 3.5, h: 0.7, fontSize: 13, color: P.dim });
  });
  s.addNotes("The same methods run on live Binance data, and you can slide back to any moment and replay it with no hindsight. Live demo: ~/fe/run.sh, then open the Dec 3 view. The grey cloud is what normal looked like before; on 3 December the market moved far outside it.");

  // --- race (2-step: everyone starts at leg 1, then moves to when it fired)
  const race = [["HMM", -66, "28.1"], ["Representation jump", -66, "13.5"], ["Wasserstein shape", 31, "1.8"], ["Baseline: vol ratio", 31, "2.0"]];
  const x0 = 3.7, x1 = 10.4, tmin = -90, tmax = 60;
  const tx = (t) => x0 + (t - tmin) / (tmax - tmin) * (x1 - x0);
  const ry0 = 2.55, rh = 0.68;
  for (const step of [0, 1]) {
    s = slide({ dur: 1600 });
    eyebrow(s, E3);
    title(s, "3 Dec sell-off: early alarms are cheap when you're noisy");
    T(s, "First alarm relative to sell-off leg 1 (05:00 UTC), BTC 1-minute bars. BTC fell 14.6% from high to low within the window.",
      { x: M, y: 1.7, w: 11, h: 0.4, fontSize: 15 });
    mono(s, "FALSE ALARMS / DAY", { x: W - M - 2.0, y: ry0 - 0.5, w: 2.0, h: 0.3, fontSize: 9, color: P.dim, align: "right" });
    race.forEach(([m, off, fa], i) => {
      const y = ry0 + i * rh, c = Number(fa) > 5 ? P.red : P.ink;
      rule(s, M, y + rh - 0.08, CW);
      T(s, m, { x: M, y: y + 0.08, w: 2.8, h: 0.42, fontFace: HEAD, fontSize: 17, color: P.ink, valign: "middle" });
      rule(s, x0, y + 0.29, x1 - x0, P.line);
      const t = step ? off : 0;
      s.addShape(pres.shapes.OVAL, { x: tx(t) - 0.11, y: y + 0.18, w: 0.22, h: 0.22, fill: { color: step ? c : P.dim }, line: { type: "none" }, objectName: `!!rd${i}` });
      if (step) {
        mono(s, `${off > 0 ? "+" : "−"}${Math.abs(off)} min`, { x: tx(off) + 0.2, y: y + 0.15, w: 1.2, h: 0.3, fontSize: 11, color: P.ink, charSpacing: 0 });
        T(s, fa, { x: W - M - 1.4, y: y + 0.06, w: 1.4, h: 0.45, fontFace: HEAD, fontSize: 22, color: Number(fa) > 5 ? P.red : P.ink, align: "right", valign: "middle" });
      }
    });
    const yb = ry0 + race.length * rh;
    vrule(s, tx(0), ry0 - 0.3, yb - ry0 + 0.2, P.amber, { line: { color: P.amber, width: 1, dashType: "dash" } });
    for (const t of [-90, -60, -30, 0, 30, 60])
      mono(s, t === 0 ? "LEG 1" : `${t > 0 ? "+" : "−"}${Math.abs(t)}`, { x: tx(t) - 0.5, y: yb, w: 1.0, h: 0.25, fontSize: 9, color: t === 0 ? P.amber : P.faint, align: "center", charSpacing: 0 });
    if (step) T(s, "With noise controlled, shape fired with plain volatility, not before it. One event: a case study, not a statistic.",
      { x: M, y: 6.3, w: 11, h: 0.5, fontFace: HEAD, fontSize: 18, italic: true, color: P.ink });
    s.addNotes(step
      ? "The HMM alarmed 66 minutes early, but it raises about 28 alarms a day, so an early alarm means little. The detectors with about 2 false alarms a day fired after the move started: the Wasserstein shape and the plain volatility baseline both at 31 minutes."
      : "Four detectors, one event. Watch where each one fired.");
  }

  // --- closing
  s = slide({ bare: true, dur: 1400 });
  mono(s, "CLOSING", { x: M, y: 0.5, w: 6, h: 0.3, objectName: "!!eyebrow" });
  T(s, "What we built, and what's next", { x: M, y: 0.82, w: CW, h: 1.1, fontFace: HEAD, fontSize: 44, color: P.ink, objectName: "!!title" });
  const built = ["A trader and an ingestor that trust the exchange, not memory: reconcile, record gaps, re-anchor.", "A pipeline you can replay: raw bronze kept untouched, monitored for 9 days.", "Regime methods describe something real; the forward-looking part is already in VIX."];
  const next = ["KV bounds on time series: compacted KV as a learned regime embedding.", "Feed order-book features from gold into the methods.", "Gate the trader by regime; backtest with and without.", "A target VIX doesn't price: stock / bond correlation."];
  [["BUILT", built, P.teal], ["NEXT", next, P.amber]].forEach(([h, items, c], j) => {
    const x = M + j * 6.0;
    mono(s, h, { x, y: 2.2, w: 3, h: 0.3, color: c });
    items.forEach((t, i) => {
      const y = 2.6 + i * 0.78;
      rule(s, x, y, 5.5);
      T(s, t, { x, y: y + 0.12, w: 5.5, h: 0.62, fontSize: 15, color: P.ink });
    });
  });
  barcode(s, 7.05, 0.32, 0.03);

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);

  // ---------- inject Morph transitions ----------
  const zip = await JSZip.loadAsync(fs.readFileSync(OUT), { createFolders: false });
  const trXml = (ms) => `<mc:AlternateContent xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"><mc:Choice xmlns:p159="http://schemas.microsoft.com/office/powerpoint/2015/09/main" Requires="p159"><p:transition spd="slow" p14:dur="${ms}" xmlns:p14="http://schemas.microsoft.com/office/powerpoint/2010/main"><p159:morph option="byObject"/></p:transition></mc:Choice><mc:Fallback><p:transition spd="slow"><p:fade/></p:transition></mc:Fallback></mc:AlternateContent>`;
  let done = 0;
  for (const [i, ms] of Object.entries(DUR)) {
    const f = `ppt/slides/slide${i}.xml`;
    let x = await zip.file(f).async("string");
    if (x.includes("<p:transition")) continue;
    if (x.includes("</p:clrMapOvr>")) x = x.replace("</p:clrMapOvr>", "</p:clrMapOvr>" + trXml(ms));
    else if (x.includes("<p:clrMapOvr/>")) x = x.replace("<p:clrMapOvr/>", "<p:clrMapOvr/>" + trXml(ms));
    else x = x.replace("</p:cSld>", "</p:cSld>" + trXml(ms));
    zip.file(f, x); done++;
  }
  for (const k of Object.keys(zip.files)) if (zip.files[k].dir) delete zip.files[k];
  fs.writeFileSync(OUT, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  console.log(`written ${OUT}: ${n} slides, morph on ${done}`);
})();
