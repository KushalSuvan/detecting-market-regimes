// Builds ../regime_detection.pptx.  Run:  cd ~/ssir/presentation/build && NODE_PATH=$PWD/node_modules node build.js
const pptxgen = require("pptxgenjs");
const React = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp = require("sharp");
const fa = require("react-icons/fa");
const { applyTheme } = require("/home/kronos/.claude/skills/synced/f83bb75e-22d9-46c8-81df-ecc0a553bf03_04b4cf69-c5a2-4140-86ef-869b388602ed/pptx/scripts/apply_theme.js");

const D = __dirname;
const OUT = `${D}/../regime_detection.pptx`;
const IMG = {
  hmm: `${D}/img/hmm.png`, wk: `${D}/img/wk.png`, mem: `${D}/img/mem.png`,
  dash: `${D}/img/grafana_full.png`, obs: `${D}/img/obs_dec3.png`,
};

// calm = teal, turbulent = amber
const THEME = {
  name: "Regimes", headFontFace: "Cambria", bodyFontFace: "Calibri",
  colors: {
    dk1: "141A2E", lt1: "FFFFFF", dk2: "39405C", lt2: "EEF1F7",
    accent1: "1A8F9C", accent2: "E07B2E", accent3: "6F5BC4", accent4: "8A93AD",
    accent5: "C9CFE2", accent6: "C9463D", hlink: "1A8F9C", folHlink: "6F5BC4",
  },
};
const HEX = THEME.colors;
const MONO = "Courier New";

async function icon(Comp, color, size = 256) {
  const svg = ReactDOMServer.renderToStaticMarkup(React.createElement(Comp, { color: "#" + color, size: String(size) }));
  return "image/png;base64," + (await sharp(Buffer.from(svg)).png().toBuffer()).toString("base64");
}

(async () => {
  const pres = new pptxgen();
  pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5
  pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
  pres.title = "Detecting market regimes";
  const C = pres.SchemeColor;
  const W = 13.333, M = 0.6;

  // ---------- layouts ----------
  pres.defineSlideMaster({
    title: "TITLE", background: { color: C.text1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: M, y: 2.3, w: 11.5, h: 1.4, fontSize: 48, bold: true, color: C.background1, fontFace: THEME.headFontFace, valign: "bottom", align: "left" }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: M, y: 3.85, w: 11, h: 1.0, fontSize: 22, color: C.accent5, valign: "top" }, text: "" } },
    ],
  });
  pres.defineSlideMaster({
    title: "SECTION", background: { color: C.text1 },
    objects: [
      { placeholder: { options: { name: "num", type: "body", x: M, y: 2.0, w: 3, h: 0.8, fontSize: 28, bold: true, color: C.accent2 }, text: "" } },
      { placeholder: { options: { name: "title", type: "title", x: M, y: 2.8, w: 11.5, h: 1.2, fontSize: 44, bold: true, color: C.background1, fontFace: THEME.headFontFace, valign: "top", align: "left" }, text: "" } },
      { placeholder: { options: { name: "body", type: "body", x: M, y: 4.1, w: 10, h: 1.2, fontSize: 20, color: C.accent5, valign: "top" }, text: "" } },
    ],
    slideNumber: { x: W - 1.1, y: 6.95, w: 0.6, h: 0.35, fontSize: 10, color: C.accent4, align: "right" },
  });
  pres.defineSlideMaster({
    title: "CONTENT", background: { color: C.background1 },
    objects: [
      { placeholder: { options: { name: "title", type: "title", x: M, y: 0.4, w: W - 2 * M, h: 0.85, fontSize: 32, bold: true, color: C.text1, fontFace: THEME.headFontFace, valign: "middle", margin: 0, align: "left" }, text: "" } },
    ],
    slideNumber: { x: W - 1.1, y: 6.95, w: 0.6, h: 0.35, fontSize: 10, color: C.accent4, align: "right" },
  });

  // ---------- helpers ----------
  const txt = (s, text, o) => s.addText(text, { isTextBox: true, fontFace: THEME.bodyFontFace, color: C.text2, fontSize: 15, valign: "top", margin: 0, ...o });
  const card = (s, x, y, w, h, fill = C.background2, name) =>
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill }, line: { color: fill }, objectName: name });
  const dot = async (s, x, y, d, Comp, bg) => {
    s.addShape(pres.shapes.OVAL, { x, y, w: d, h: d, fill: { color: bg }, line: { color: bg } });
    s.addImage({ data: await icon(Comp, "FFFFFF"), x: x + d * 0.25, y: y + d * 0.25, w: d * 0.5, h: d * 0.5 });
  };
  const stat = (s, x, y, w, big, label, color = C.accent1) => {
    txt(s, big, { x, y, w, h: 0.75, fontSize: 40, bold: true, color, fontFace: THEME.headFontFace, valign: "bottom" });
    txt(s, label, { x, y: y + 0.8, w, h: 0.7, fontSize: 13, color: C.text2 });
  };
  const caption = (s, text, x, y, w) => txt(s, text, { x, y, w, h: 0.35, fontSize: 11, italic: true, color: C.accent4 });
  const arrow = (s, x, y, w, h = 0.25) => s.addShape(pres.shapes.RIGHT_ARROW, { x, y, w, h, fill: { color: C.accent4 }, line: { color: C.accent4 } });
  const code = (s, lines, x, y, w, h, fontSize = 12, name) => {
    card(s, x, y, w, h, C.text1, name);
    txt(s, lines.map((l, i) => ({ text: l.t ?? l, options: { color: l.c ?? C.accent5, bold: !!l.b, breakLine: i < lines.length - 1 } })),
      { x: x + 0.3, y: y + 0.25, w: w - 0.6, h: h - 0.5, fontSize, fontFace: MONO });
  };
  const content = (title, section) => {
    const s = pres.addSlide({ masterName: "CONTENT", sectionTitle: section });
    s.addText(title, { placeholder: "title" });
    return s;
  };
  const divider = (section, num, title, body, notes) => {
    pres.addSection({ title: section });
    const s = pres.addSlide({ masterName: "SECTION", sectionTitle: section });
    s.addText(num, { placeholder: "num" });
    s.addText(title, { placeholder: "title" });
    s.addText(body, { placeholder: "body" });
    if (notes) s.addNotes(notes);
    return s;
  };

  // =====================================================================
  // Opening
  // =====================================================================
  pres.addSection({ title: "Opening" });
  let s = pres.addSlide({ masterName: "TITLE", sectionTitle: "Opening" });
  s.addText("Detecting market regimes", { placeholder: "title" });
  s.addText("A trader that reconciles, a pipeline you can replay, and the methods on top", { placeholder: "body" });
  for (const [i, c] of [C.accent1, C.accent2].entries())
    s.addShape(pres.shapes.OVAL, { x: M + i * 0.32, y: 1.75, w: 0.22, h: 0.22, fill: { color: c }, line: { color: c } });
  txt(s, "Project elective  ·  trader · pipeline · ssir  ·  December 2026", { x: M, y: 6.5, w: 10, h: 0.4, fontSize: 14, color: C.accent4 });

  s = content("Three parts, built in parallel", "Opening");
  const parts = [
    ["01", "Trader", "Its moat is reconciliation: what Binance sends, why that's hard, and how we keep a book we can trust.", fa.FaRobot, C.accent2],
    ["02", "Pipeline", "A data pipeline built on good data-engineering principles: Spark, bronze/silver/gold, Azure, monitored.", fa.FaDatabase, C.accent1],
    ["03", "Methods", "Regime detection: simple models first, tested honestly, then run live in the observatory.", fa.FaFlask, C.accent3],
  ];
  for (const [i, [n, h, body, ic, col]] of parts.entries()) {
    const x = M + i * 4.1, y = 1.7;
    card(s, x, y, 3.85, 4.4, C.background2, `part-${n}`);
    await dot(s, x + 0.35, y + 0.4, 0.8, ic, col);
    txt(s, n, { x: x + 1.35, y: y + 0.42, w: 2.2, h: 0.35, fontSize: 14, bold: true, color: col });
    txt(s, h, { x: x + 1.35, y: y + 0.75, w: 2.3, h: 0.5, fontSize: 24, bold: true, color: C.text1, fontFace: THEME.headFontFace });
    txt(s, body, { x: x + 0.35, y: y + 1.7, w: 3.15, h: 2.4, fontSize: 16 });
  }
  s.addNotes("Three parts. The trader and the pipeline share one hard problem, keeping an order book you can trust, so we start there. Then the pipeline as a piece of data engineering, and finally the regime-detection methods.");

  // =====================================================================
  // 01 Trader: reconciliation
  // =====================================================================
  const S1 = "Trader: reconciliation";
  divider(S1, "01", "The trader's moat: reconciliation", "Before you trade on an order book, you have to know the book is right.");

  // --- what Binance sends
  s = content("What Binance actually sends", S1);
  txt(s, "WebSocket: a diff every 100 ms", { x: M, y: 1.45, w: 6, h: 0.4, fontSize: 17, bold: true, color: C.text1 });
  code(s, [
    "{",
    { t: '  "e": "depthUpdate",' },
    { t: '  "E": 1796826359614,          ← event time', c: HEX.accent5 },
    { t: '  "s": "BTCUSDT",' },
    { t: '  "U": 104978293192,           ← first update ID', c: HEX.accent2, b: true },
    { t: '  "u": 104978293228,           ← final update ID', c: HEX.accent2, b: true },
    { t: '  "b": [["49515.04", "1.45626"],' },
    { t: '        ["44563.00", "0.00000"]],  ← qty 0: remove', c: HEX.accent1 },
    { t: '  "a": [["49515.05", "0.82038"], ...]' },
    "}",
  ], M, 1.9, 6.3, 3.9, 13, "diff-code");
  txt(s, "Real frame from our lake, 9 Dec 14:25 UTC (prices shortened)", { x: M, y: 5.9, w: 6.3, h: 0.35, fontSize: 11, italic: true, color: C.accent4 });

  txt(s, "REST: a snapshot, on request", { x: 7.2, y: 1.45, w: 5.5, h: 0.4, fontSize: 17, bold: true, color: C.text1 });
  code(s, [
    "GET /api/v3/depth?limit=5000",
    "{",
    { t: '  "lastUpdateId": 104978331166,', c: HEX.accent2, b: true },
    { t: '  "bids": [["49534.51", "0.03238"],' },
    { t: '           ... 5,000 levels ],' },
    { t: '  "asks": [["49534.52", "1.78438"],' },
    { t: '           ... 5,000 levels ]' },
    "}",
  ], 7.2, 1.9, 5.53, 3.1, 13, "snap-code");
  card(s, 7.2, 5.2, 5.53, 1.2, C.background2, "sends-note");
  txt(s, [
    { text: "Diffs carry only ", options: {} }, { text: "changes", options: { bold: true, color: C.text1 } },
    { text: ", tagged with an update-ID range. The snapshot is the ", options: {} }, { text: "state", options: { bold: true, color: C.text1 } },
    { text: ", tagged with one ID. Everything rests on lining the two up.", options: {} },
  ], { x: 7.5, y: 5.3, w: 4.95, h: 1.0, fontSize: 14, valign: "middle" });
  s.addNotes("This is what the exchange gives you. Over the WebSocket, every 100 milliseconds, a diff: the price levels that changed, with absolute quantities, and a zero meaning the level is gone. Each diff covers a range of update IDs, U to u. Over REST you can ask for a snapshot of the whole book, up to 5,000 levels a side, stamped with lastUpdateId. Two different channels, two different shapes of data.");

  // --- challenges
  s = content("The system design challenges it poses", S1);
  const ch = [
    [fa.FaPuzzlePiece, "Changes, not state", "A diff means nothing without the book it applies to. You must start from a snapshot."],
    [fa.FaRandom, "Two channels race", "Snapshot by REST, diffs by WebSocket. Neither knows when the other was taken."],
    [fa.FaSortNumericDown, "Order is everything", "Skip or reorder one diff and the book is wrong, silently, from then on."],
    [fa.FaUnlink, "Connections drop", "Networks blink, and Binance closes every connection after 24 h. Each reconnect is a possible hole."],
    [fa.FaWeightHanging, "Snapshots are costly", "5,000 levels cost 250 request weight. You can't refetch on every doubt."],
    [fa.FaCalculator, "Numbers must be exact", "Prices and sizes arrive as decimal strings. Floats would drift a book apart over millions of updates."],
  ];
  for (const [i, [ic, h, b]] of ch.entries()) {
    const x = M + (i % 3) * 4.1, y = 1.55 + Math.floor(i / 3) * 2.6;
    card(s, x, y, 3.85, 2.35, C.background2, `ch-${i}`);
    await dot(s, x + 0.3, y + 0.3, 0.6, ic, i < 3 ? C.accent2 : C.text2);
    txt(s, h, { x: x + 1.05, y: y + 0.38, w: 2.65, h: 0.45, fontSize: 18, bold: true, color: C.text1, valign: "middle" });
    txt(s, b, { x: x + 0.3, y: y + 1.1, w: 3.25, h: 1.15, fontSize: 15 });
  }
  s.addNotes("Six problems fall out of that. The first three are about correctness: diffs are relative, the two channels race, and order matters absolutely. The last three are operational: connections drop, snapshots are expensive, and the numbers must stay exact.");

  // --- consistent book
  s = content("Fetching a consistent order book", S1);
  const stepsB = [
    ["1", "Open the stream and buffer diffs", "before asking for anything else"],
    ["2", "Take a REST snapshot", "its lastUpdateId = L"],
    ["3", "Drop buffered diffs with u ≤ L", "already inside the snapshot"],
    ["4", "First diff must satisfy U ≤ L+1 ≤ u", "it bridges the snapshot"],
    ["5", "Every next diff: U = previous u + 1", "no hole, no overlap"],
    ["6", "Broken? The book is invalid: resync", "fresh snapshot, start again"],
  ];
  for (const [i, [n, h, sub]] of stepsB.entries()) {
    const y = 1.5 + i * 0.85;
    const col = i === 5 ? C.accent6 : i >= 3 ? C.accent2 : C.text2;
    s.addShape(pres.shapes.OVAL, { x: M, y: y + 0.08, w: 0.55, h: 0.55, fill: { color: col }, line: { color: col } });
    txt(s, n, { x: M, y: y + 0.08, w: 0.55, h: 0.55, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
    txt(s, h, { x: M + 0.8, y: y + 0.02, w: 5.6, h: 0.4, fontSize: 16, bold: true, color: C.text1 });
    txt(s, sub, { x: M + 0.8, y: y + 0.4, w: 5.6, h: 0.35, fontSize: 13 });
  }
  // the update-ID ruler
  const rx = 7.35, rw = 5.38;
  card(s, rx, 1.5, rw, 5.05, C.background2, "ruler");
  txt(s, "Update IDs over time", { x: rx + 0.3, y: 1.7, w: rw - 0.6, h: 0.35, fontSize: 14, bold: true, color: C.text1 });
  const diffsR = [[0, 0.95, "drop"], [1.05, 2.0, "drop"], [2.1, 3.05, "bridge"], [3.15, 4.1, "apply"]];
  const by = 3.05;
  for (const [a, b, k] of diffsR) {
    const col = k === "drop" ? C.accent5 : k === "bridge" ? C.accent2 : C.accent1;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: rx + 0.35 + a, y: by, w: b - a, h: 0.55, rectRadius: 0.06, fill: { color: col }, line: { color: col } });
    txt(s, k === "drop" ? "dropped" : k === "bridge" ? "first" : "next", { x: rx + 0.35 + a, y: by, w: b - a, h: 0.55, fontSize: 12, bold: true, color: k === "drop" ? C.text2 : C.background1, align: "center", valign: "middle" });
    txt(s, "U…u", { x: rx + 0.35 + a, y: by + 0.6, w: b - a, h: 0.3, fontSize: 11, color: C.accent4, align: "center" });
  }
  const Lx = rx + 0.35 + 2.55;
  s.addShape(pres.shapes.LINE, { x: Lx, y: 2.45, w: 0, h: by - 2.45, line: { color: C.accent6, width: 2, dashType: "dash" } });
  txt(s, "snapshot: L+1 falls inside the first diff", { x: Lx - 1.9, y: 2.12, w: 3.8, h: 0.3, fontSize: 12, bold: true, color: C.accent6, align: "center" });
  txt(s, [
    { text: "Grey diffs are already in the snapshot. The amber one straddles L+1, so the book continues exactly where the snapshot stops. From then on, each diff must start where the last one ended.", options: {} },
  ], { x: rx + 0.3, y: 4.25, w: rw - 0.6, h: 2.1, fontSize: 14 });
  s.addNotes("Binance documents the procedure, and every step matters. Buffer the stream first, then snapshot, so the buffer is guaranteed to overlap the snapshot. Throw away diffs the snapshot already contains. The first diff you apply must straddle lastUpdateId plus one. After that, each diff's first ID must be exactly the previous final ID plus one. Any break means the book is no longer trustworthy and you start again from a fresh snapshot.");

  // --- our reconciliation
  s = content("How we reconcile: detect, record, re-anchor", S1);
  const rec = [
    ["Ingestor", "live, always on", C.text2, ["Reads only U and u from each frame, never edits it", "Gap (U ≠ previous u + 1): snapshot at once", "A snapshot every 10 min as a fresh anchor"]],
    ["Silver", "batch", C.accent1, ["Drop duplicate diffs on (symbol, U, u)", "Flag every gap: is_gap", "segment_id = each gap-free stretch; snapshots pinned to the segment they bridge"]],
    ["Gold", "batch", C.accent2, ["Rebuild each segment from its own anchor", "Best bid / ask every second, exact decimals", "Crossed-book flag: a bid ≥ ask means reconciliation failed"]],
  ];
  for (const [i, [h, sub, col, items]] of rec.entries()) {
    const x = M + i * 4.1, y = 1.55;
    card(s, x, y, 3.85, 3.75, C.background2, `rec-${i}`);
    s.addShape(pres.shapes.OVAL, { x: x + 0.3, y: y + 0.35, w: 0.32, h: 0.32, fill: { color: col }, line: { color: col } });
    txt(s, h, { x: x + 0.8, y: y + 0.25, w: 2.8, h: 0.5, fontSize: 20, bold: true, color: C.text1, valign: "middle" });
    txt(s, sub, { x: x + 0.8, y: y + 0.72, w: 2.8, h: 0.3, fontSize: 12, color: C.accent4 });
    txt(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })), { x: x + 0.3, y: y + 1.2, w: 3.3, h: 2.4, fontSize: 14, paraSpaceAfter: 6 });
    if (i < 2) arrow(s, x + 3.88, y + 1.75, 0.19, 0.3);
  }
  card(s, M, 5.6, W - 2 * M, 0.95, C.text1, "gaps-data");
  txt(s, [
    { text: "Gaps are data, not secrets. ", options: { bold: true, color: C.background1 } },
    { text: "Nothing is silently filled: every hole is recorded, and the book restarts from a snapshot that provably bridges it.", options: { color: C.accent5 } },
  ], { x: M + 0.35, y: 5.65, w: W - 2 * M - 0.7, h: 0.85, fontSize: 16, valign: "middle" });
  s.addNotes("We split the procedure across the system. The ingestor is deliberately dumb: it stores every frame untouched, peeks only at the update IDs, and takes a snapshot the moment it sees a gap, plus one every ten minutes. Silver turns the stream into gap-free segments and pins each snapshot to the segment it bridges. Gold replays each segment from its anchor. A crossed book in gold is our alarm that reconciliation went wrong.");

  // --- other venues
  s = content("The same pattern on other exchanges", S1);
  const hdr = (t) => ({ text: t, options: { bold: true, color: HEX.lt1, fill: { color: HEX.dk1 }, fontSize: 14 } });
  const cell = (t, o = {}) => ({ text: t, options: { fontSize: 14, color: HEX.dk2, ...o } });
  s.addTable([
    [hdr("Exchange"), hdr("Snapshot"), hdr("Sequencing in each update"), hdr("Integrity check"), hdr("On a break")],
    [cell("Binance", { bold: true }), cell("REST, lastUpdateId"), cell("U, u: next U = previous u + 1"), cell("ID continuity"), cell("new snapshot")],
    [cell("OKX", { bold: true }), cell("first WebSocket message"), cell("prevSeqId must equal previous seqId"), cell("CRC32 checksum of top levels"), cell("resubscribe")],
    [cell("Bybit", { bold: true }), cell("snapshot message on subscribe"), cell("update ID u increases by 1"), cell("ID continuity"), cell("new snapshot")],
    [cell("Kraken", { bold: true }), cell("snapshot message on subscribe"), cell("ordered updates"), cell("CRC32 checksum of top 10"), cell("resubscribe")],
  ], { x: M, y: 1.6, w: W - 2 * M, colW: [1.7, 2.6, 3.4, 2.65, 1.78], rowH: 0.62, border: { type: "solid", pt: 0.5, color: "D5DAE6" }, fill: { color: HEX.lt1 }, fontFace: THEME.bodyFontFace, valign: "middle", margin: [0.04, 0.1, 0.04, 0.1] });
  card(s, M, 5.2, W - 2 * M, 1.2, C.background2, "venues-note");
  await dot(s, M + 0.3, 5.42, 0.75, fa.FaProjectDiagram, C.accent1);
  txt(s, "Snapshot + sequenced deltas + gap detection is the shape of every venue's book feed. The ingestor's contract (store raw, detect, re-anchor) carries over; only the field names change.",
    { x: M + 1.3, y: 5.3, w: W - 2 * M - 1.6, h: 1.0, fontSize: 15, color: C.text1, valign: "middle" });
  s.addNotes("This isn't Binance-specific. OKX, Bybit and Kraken all send a snapshot followed by sequenced updates; some add a checksum of the top of the book. So the design generalises: store raw, check the sequence, re-anchor on a break.");

  // --- trader reconciles too
  s = content("The trader trusts the exchange, not its memory", S1);
  const tsteps = ["Closed bars", "Strategy", "Orders", "Guards", "Exchange", "Verify"];
  const tw = 1.75, tg = (W - 2 * M - 6 * tw) / 5;
  for (const [i, h] of tsteps.entries()) {
    const x = M + i * (tw + tg), col = i === 5 ? C.accent2 : C.text2;
    card(s, x, 1.5, tw, 0.75, col, `tstep-${i}`);
    txt(s, h, { x, y: 1.5, w: tw, h: 0.75, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
    if (i < 5) arrow(s, x + tw + 0.04, 1.76, tg - 0.08);
  }
  const tr = [
    [fa.FaWallet, "Orders from the real balance", "Every cycle reads balances from the exchange. After a crash, whatever already happened is simply accounted for."],
    [fa.FaRedo, "Once per bar", "The bar a decision was made on is saved. Running the same cycle twice does nothing the second time."],
    [fa.FaFingerprint, "Deterministic order IDs", "Client order IDs come from strategy, bar time and asset, so a retried order can be recognised."],
    [fa.FaBalanceScaleLeft, "Verify, or halt", "After trading, holdings are checked against the target. More than 2% off: halt until a human clears it."],
  ];
  for (const [i, [ic, h, b]] of tr.entries()) {
    const x = M + (i % 2) * 6.15, y = 2.65 + Math.floor(i / 2) * 1.75;
    card(s, x, y, 5.95, 1.55, C.background2, `tr-${i}`);
    await dot(s, x + 0.3, y + 0.35, 0.7, ic, i === 3 ? C.accent2 : C.accent1);
    txt(s, h, { x: x + 1.25, y: y + 0.2, w: 4.5, h: 0.4, fontSize: 17, bold: true, color: C.text1 });
    txt(s, b, { x: x + 1.25, y: y + 0.6, w: 4.5, h: 0.85, fontSize: 14 });
  }
  caption(s, "Guards before every order: 50 USDT max order · 100 USDT max position · 10% drawdown halt · signals older than 130 min refused · 25 tests against a fake exchange", M, 6.25, W - 2 * M);
  s.addNotes("The same idea, applied to the trader's own state: the exchange is the source of truth, not the bot's memory. Orders are always computed from real balances, a cycle runs at most once per bar, order IDs are deterministic, and after trading the bot checks that what it holds matches what it meant to hold, halting if not.");

  // =====================================================================
  // 02 Pipeline
  // =====================================================================
  const S2 = "Pipeline";
  divider(S2, "02", "The pipeline", "A data pipeline, built on good data-engineering principles.");

  // --- architecture
  s = content("Architecture: capture live, refine on a schedule", S2);
  const arch = [["Binance", "WS + REST", C.text2], ["Ingestor", "always on, no Spark", C.text2], ["Landing", "gzip per minute", C.accent4],
                ["Bronze", "raw, append-only", C.accent4], ["Silver", "typed, gaps flagged", C.accent1], ["Gold", "top of book, 1 s", C.accent2]];
  const aw = 1.8, ag = (W - 2 * M - 6 * aw) / 5;
  for (const [i, [h, sub, col]] of arch.entries()) {
    const x = M + i * (aw + ag);
    card(s, x, 1.6, aw, 1.25, col, `arch-${i}`);
    txt(s, h, { x, y: 1.72, w: aw, h: 0.45, fontSize: 17, bold: true, color: C.background1, align: "center" });
    txt(s, sub, { x, y: 2.17, w: aw, h: 0.45, fontSize: 12, color: C.background1, align: "center" });
    if (i < 5) arrow(s, x + aw + 0.04, 2.1, ag - 0.08);
  }
  // spans
  s.addShape(pres.shapes.LINE, { x: M, y: 3.1, w: 2 * aw + ag, h: 0, line: { color: C.text2, width: 1.5 } });
  txt(s, "Python service, Docker, restart always", { x: M, y: 3.17, w: 2 * aw + ag, h: 0.3, fontSize: 12, color: C.text2, align: "center" });
  const sx = M + 3 * (aw + ag);
  s.addShape(pres.shapes.LINE, { x: sx, y: 3.1, w: 3 * aw + 2 * ag, h: 0, line: { color: C.accent1, width: 1.5 } });
  txt(s, "PySpark jobs, every 15 min", { x: sx, y: 3.17, w: 3 * aw + 2 * ag, h: 0.3, fontSize: 12, color: C.accent1, align: "center" });
  card(s, M, 3.75, W - 2 * M, 0.75, C.background2, "monitor");
  txt(s, [
    { text: "Monitoring:  ", options: { bold: true, color: C.text1 } },
    { text: "ingestor metrics + job results (Pushgateway) → Prometheus → Grafana" },
  ], { x: M + 0.3, y: 3.75, w: W - 2 * M - 0.6, h: 0.75, fontSize: 15, valign: "middle" });
  const pr = [["Bronze is ground truth", "append-only, byte-for-byte"], ["Everything is rebuildable", "silver from bronze, gold from silver"],
              ["Numbers are exact", "DECIMAL(38,18), never floats"], ["Spec-driven", "a constitution, 7 specs, 6 ADRs"]];
  for (const [i, [h, b]] of pr.entries()) {
    const x = M + i * 3.07;
    txt(s, h, { x, y: 4.9, w: 2.9, h: 0.4, fontSize: 16, bold: true, color: C.text1 });
    txt(s, b, { x, y: 5.3, w: 2.9, h: 0.6, fontSize: 14 });
  }
  s.addNotes("Two halves with a file contract between them. Capture has to be live, so a small Python ingestor runs all the time and only writes files. Refinement can catch up, so Spark runs every 15 minutes. Everything is written down first: a constitution of rules, a spec per component, and an architecture decision record for every real choice.");

  // --- spark vs flink
  s = content("Why Spark, not Flink", S2);
  card(s, M, 1.55, 6.0, 3.65, C.background2, "spark");
  await dot(s, M + 0.3, 1.8, 0.65, fa.FaCheck, C.accent1);
  txt(s, "Spark: what we chose", { x: M + 1.15, y: 1.88, w: 4.6, h: 0.5, fontSize: 20, bold: true, color: C.text1 });
  txt(s, ["Replay is just a batch job over bronze", "PySpark is a first-class Python API", "The lakehouse formats (Delta, Parquet) are native to it", "On Azure: no managed Flink since HDInsight on AKS was retired"]
    .map((t, k, a) => ({ text: t, options: { bullet: true, breakLine: k < a.length - 1 } })), { x: M + 0.35, y: 2.7, w: 5.4, h: 2.4, fontSize: 15, paraSpaceAfter: 6 });
  card(s, 6.73, 1.55, 6.0, 3.65, C.background2, "flink");
  await dot(s, 7.03, 1.8, 0.65, fa.FaTimes, C.accent4);
  txt(s, "Flink: what we gave up", { x: 7.88, y: 1.88, w: 4.6, h: 0.5, fontSize: 20, bold: true, color: C.text1 });
  txt(s, ["True per-event streaming with managed state", "Lower latency, which historical capture doesn't need", "A JVM-first ecosystem for a Python project"]
    .map((t, k, a) => ({ text: t, options: { bullet: true, breakLine: k < a.length - 1 } })), { x: 7.08, y: 2.7, w: 5.4, h: 2.4, fontSize: 15, paraSpaceAfter: 6 });
  card(s, M, 5.45, W - 2 * M, 1.1, C.text1, "tradeoff");
  txt(s, [
    { text: "The trade-off we accepted: ", options: { bold: true, color: C.background1 } },
    { text: "rebuilding the book is sequential and stateful, so it runs as a grouped pandas function per (symbol, segment). And the ingestor stays outside Spark, so capture never waits on processing.", options: { color: C.accent5 } },
  ], { x: M + 0.35, y: 5.5, w: W - 2 * M - 0.7, h: 1.0, fontSize: 15, valign: "middle" });
  s.addNotes("ADR-0001 and 0002. Flink is the textbook choice for streaming, but our need is capture now and refine later, and replaying is just a batch job in Spark. Python is first-class, and Azure no longer offers managed Flink. The cost is that order book reconstruction, which is inherently sequential, runs as a grouped pandas function per segment rather than as true event streaming.");

  // --- medallion
  s = content("Bronze, silver, gold: never tamper with the raw", S2);
  const med = [
    ["Bronze", "ground truth", C.accent4, ["Append-only; nothing updated or deleted", "Payload stored byte-for-byte, as a string", "Metadata only in an envelope around it", "Partitioned by hour"]],
    ["Silver", "clean and checked", C.accent1, ["Typed: prices as DECIMAL(38,18)", "Duplicates dropped", "is_gap and segment_id on every diff", "Snapshots linked to their segment"]],
    ["Gold", "ready to use", C.accent2, ["top_of_book_1s: best bid / ask and sizes", "Spread in basis points", "Crossed-book flag", "What models and dashboards read"]],
  ];
  for (const [i, [h, sub, col, items]] of med.entries()) {
    const x = M + i * 4.1, y = 1.55;
    card(s, x, y, 3.85, 3.6, C.background2, `med-${i}`);
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x: x + 0.3, y: y + 0.3, w: 1.5, h: 0.5, rectRadius: 0.25, fill: { color: col }, line: { color: col } });
    txt(s, h, { x: x + 0.3, y: y + 0.3, w: 1.5, h: 0.5, fontSize: 16, bold: true, color: C.background1, align: "center", valign: "middle" });
    txt(s, sub, { x: x + 1.95, y: y + 0.3, w: 1.7, h: 0.5, fontSize: 13, color: C.accent4, valign: "middle" });
    txt(s, items.map((t, k) => ({ text: t, options: { bullet: true, breakLine: k < items.length - 1 } })), { x: x + 0.3, y: y + 1.05, w: 3.3, h: 2.4, fontSize: 14, paraSpaceAfter: 6 });
  }
  card(s, M, 5.4, W - 2 * M, 1.15, C.text1, "why-raw");
  txt(s, [
    { text: "Why: ", options: { bold: true, color: C.background1 } },
    { text: "market data not captured live is gone for good, so the raw record is the only truth we can replay. Fixing a bug means changing code and replaying from bronze, never patching data by hand.", options: { color: C.accent5 } },
  ], { x: M + 0.35, y: 5.45, w: W - 2 * M - 0.7, h: 1.05, fontSize: 15, valign: "middle" });
  s.addNotes("This is the Databricks medallion pattern, and the reason for it here is simple: the order book cannot be re-downloaded. Bronze keeps exactly what Binance sent, so every downstream table can be rebuilt. If silver or gold has a bug, we fix the code and replay; we never edit data.");

  // --- azure
  s = content("Deployed with one push to an Azure VM", S2);
  const dep = [["git push", "to main", fa.FaCodeBranch], ["GitHub Actions", "deploy workflow", fa.FaCogs], ["rsync to the VM", "data/ left untouched", fa.FaSync], ["docker compose up", "only changed services restart", fa.FaDocker]];
  const dw2 = 2.75, dg = (W - 2 * M - 4 * dw2) / 3;
  for (const [i, [h, sub, ic]] of dep.entries()) {
    const x = M + i * (dw2 + dg);
    card(s, x, 1.55, dw2, 1.55, C.background2, `dep-${i}`);
    await dot(s, x + 0.25, 1.8, 0.6, ic, C.text2);
    txt(s, h, { x: x + 1.0, y: 1.75, w: dw2 - 1.1, h: 0.6, fontSize: 16, bold: true, color: C.text1, valign: "middle" });
    txt(s, sub, { x: x + 0.25, y: 2.5, w: dw2 - 0.4, h: 0.45, fontSize: 13 });
    if (i < 3) arrow(s, x + dw2 + 0.05, 2.2, dg - 0.1);
  }
  card(s, M, 3.45, 5.6, 3.05, C.text1, "vm");
  txt(s, "The VM", { x: M + 0.35, y: 3.65, w: 5, h: 0.45, fontSize: 18, bold: true, color: C.background1 });
  txt(s, [
    { text: "Ubuntu, Central India: ", options: { bold: true, color: C.background1 } }, { text: "Binance blocks US IPs; the student subscription limits regions", options: { color: C.accent5, breakLine: true } },
    { text: "B2s, 2 vCPU / 4 GB: ", options: { bold: true, color: C.background1 } }, { text: "Spark wants about 2 GB", options: { color: C.accent5, breakLine: true } },
    { text: "Created by one script; ", options: { bold: true, color: C.background1 } }, { text: "cloud-init installs Docker on first boot", options: { color: C.accent5 } },
  ], { x: M + 0.35, y: 4.2, w: 4.9, h: 2.2, fontSize: 14, paraSpaceAfter: 8 });
  txt(s, "Five containers, one docker-compose file", { x: 6.6, y: 3.45, w: 6.1, h: 0.4, fontSize: 16, bold: true, color: C.text1 });
  const cons = [["ingestor", "captures the book, exposes metrics", C.text2], ["lakehouse", "bronze → silver → gold every 15 min", C.accent1], ["pushgateway", "receives each job's result", C.accent4], ["prometheus", "stores metrics for 30 days", C.accent2], ["grafana", "the dashboard, port 3000", C.accent3]];
  for (const [i, [n, d, col]] of cons.entries()) {
    const y = 3.95 + i * 0.5;
    s.addShape(pres.shapes.OVAL, { x: 6.6, y: y + 0.11, w: 0.22, h: 0.22, fill: { color: col }, line: { color: col } });
    txt(s, n, { x: 7.0, y, w: 1.75, h: 0.45, fontSize: 14, bold: true, color: C.text1, fontFace: MONO, valign: "middle" });
    txt(s, d, { x: 8.8, y, w: 3.9, h: 0.45, fontSize: 14, valign: "middle" });
  }
  s.addNotes("Deployment is deliberately minimal: one VM running docker compose, updated by GitHub Actions on every push. The lake on the VM is never touched by a deploy. Central India because Binance blocks US addresses and the student subscription restricts regions; a B2s because Spark needs about two gigabytes.");

  // --- storage
  s = content("How the storage is arranged", S2);
  code(s, [
    { t: "data/", c: HEX.lt1, b: true },
    { t: "├─ landing/binance_spot/" },
    { t: "│    date=2026-12-09/" },
    { t: "│      1426_21384f9c.jsonl.gz", c: HEX.accent2 },
    { t: "├─ bronze/depth/" },
    { t: "│    hour=2026-12-09T14/  *.parquet", c: HEX.accent2 },
    { t: "├─ silver/diffs/          *.parquet" },
    { t: "├─ silver/snapshots/      *.parquet" },
    { t: "└─ gold/top_of_book_1s/   *.parquet" },
  ], M, 1.55, 6.3, 4.95, 15, "tree");
  const st = [
    ["Landing", "One gzip file per minute: minute + run ID. Written as .part, renamed when complete, so a reader never sees half a file."],
    ["Bronze", "Loads whatever is in landing, then deletes it: what's still in landing is what's new. Partitioned by hour."],
    ["Silver and gold", "Plain Parquet, rewritten each run. Simple to reason about; Delta comes back when two jobs share a table."],
    ["Retention", "On the laptop, a rolling window keeps the disk from filling. On cloud storage, keep everything."],
  ];
  for (const [i, [h, b]] of st.entries()) {
    const y = 1.55 + i * 1.25;
    txt(s, h, { x: 7.3, y, w: 5.4, h: 0.4, fontSize: 16, bold: true, color: C.text1 });
    txt(s, b, { x: 7.3, y: y + 0.38, w: 5.43, h: 0.85, fontSize: 14 });
  }
  s.addNotes("The layout follows the layers. Landing is partitioned by date and holds one file per minute; bronze is partitioned by hour; silver and gold are plain Parquet tables. The design is ready to point at Azure Data Lake Storage with the same relative paths.");

  // --- proof of work
  s = content("Proof of work: Prometheus has watched it run", S2);
  const gh = 5.55, gw = gh * 3200 / 2600;
  s.addImage({ path: IMG.dash, x: W - M - gw, y: 1.45, w: gw, h: gh });
  caption(s, "Grafana over the whole run, 30 Nov to 9 Dec", W - M - gw, 7.02, gw);
  const pw = W - 2 * M - gw - 0.4;
  const ps = [["6.97M", "order-book frames stored", C.accent1], ["99.79%", "ingestor uptime over the run", C.accent1], ["0", "sequence gaps detected", C.accent2], ["9 days", "since monitoring began", C.text2]];
  for (const [i, [big, label, col]] of ps.entries()) {
    const y = 1.45 + i * 1.35;
    txt(s, big, { x: M, y, w: pw, h: 0.75, fontSize: 38, bold: true, color: col, fontFace: THEME.headFontFace, valign: "bottom" });
    txt(s, label, { x: M, y: y + 0.78, w: pw, h: 0.4, fontSize: 14 });
  }
  s.addNotes("This is the proof that it runs. Prometheus has scraped the ingestor since 30 November: about seven million frames stored, 99.8 percent uptime while running, and no sequence gaps. When Binance dropped the WebSocket on 30 November, the ingestor reconnected 1.25 seconds later and resynced from fresh snapshots. Live demo: http://localhost:3000/d/pipeline/binance-order-book-pipeline?orgId=1&from=1796053795000&to=now&kiosk");

  // =====================================================================
  // 03 Methods
  // =====================================================================
  const S3 = "Methods";
  divider(S3, "03", "The methods: detecting regimes", "Simple models first, each tested against a strong baseline, then run live.");

  // --- problem
  s = content("Markets switch regimes, and a fixed strategy doesn't notice", S3);
  txt(s, "Problem statement", { x: M, y: 1.6, w: 6, h: 0.4, fontSize: 18, bold: true, color: C.text1 });
  txt(s, [
    { text: "Volatility clusters: long calm stretches, short turbulent ones. A rule tuned in one regime behaves differently in the other.", options: { breakLine: true } },
    { text: " ", options: { breakLine: true, fontSize: 8 } },
    { text: "Goal: ", options: { bold: true, color: C.text1 } },
    { text: "detect the current regime causally, using only data available at that moment, and measure whether it tells us anything the market hasn't already priced." },
  ], { x: M, y: 2.1, w: 5.8, h: 2.6, fontSize: 17 });
  const reg = [["Calm", "13%", "116", C.accent1, fa.FaWater], ["Turbulent", "39%", "35", C.accent2, fa.FaBolt]];
  for (const [i, [name, v1, v2, col, ic]] of reg.entries()) {
    const x = 7.0 + i * 2.95;
    card(s, x, 1.6, 2.7, 4.2, C.background2, `regime-${name}`);
    await dot(s, x + 0.3, 1.85, 0.6, ic, col);
    txt(s, name, { x: x + 1.05, y: 1.95, w: 1.6, h: 0.45, fontSize: 18, bold: true, color: C.text1 });
    stat(s, x + 0.3, 2.65, 2.2, v1, "annual volatility", col);
    stat(s, x + 0.3, 4.15, 2.2, v2, "trading days: typical stay", col);
  }
  caption(s, "2-state HMM on SPY daily returns, fitted on 2008–2015 (notebook 01)", 7.0, 5.95, 5.7);
  s.addNotes("Regimes are real and persistent: the HMM finds a calm regime at 13% annual volatility lasting about 116 trading days, and a turbulent one at 39% lasting about 35. The question is whether knowing the regime helps.");

  // --- harness
  s = content("Every method faces the same honest test", S3);
  const rows = [
    [fa.FaBullseye, "Target", "Next-21-day SPY realized volatility. It is forecastable, so regime information should show up here first."],
    [fa.FaBalanceScale, "Baseline to beat", "HAR (realized vol over a week, month, quarter) plus log VIX."],
    [fa.FaCut, "Split", "Fit on 2007–2015, test on 2016–2026, with a purge gap at the boundary."],
    [fa.FaCheckDouble, "Scoring", "Out-of-sample R², and Diebold–Mariano tests with Newey–West errors."],
    [fa.FaVial, "Sanity check first", "Each method must recover regimes planted in synthetic data."],
  ];
  for (const [i, [ic, h, b]] of rows.entries()) {
    const y = 1.55 + i * 1.0;
    await dot(s, M, y, 0.6, ic, C.text2);
    txt(s, h, { x: M + 0.85, y: y - 0.02, w: 6.2, h: 0.35, fontSize: 16, bold: true, color: C.text1 });
    txt(s, b, { x: M + 0.85, y: y + 0.33, w: 6.3, h: 0.6, fontSize: 14 });
  }
  card(s, 8.3, 1.55, 4.43, 4.6, C.background2, "vix-callout");
  txt(s, "Out-of-sample R²", { x: 8.65, y: 1.85, w: 3.8, h: 0.4, fontSize: 15, bold: true, color: C.text1 });
  stat(s, 8.65, 2.3, 1.8, "0.34", "HAR alone", C.accent4);
  stat(s, 10.6, 2.3, 1.9, "0.48", "HAR + VIX", C.accent2);
  txt(s, "The options market already prices much of the regime. That is the wall every method has to climb.", { x: 8.65, y: 4.05, w: 3.8, h: 1.6, fontSize: 15, italic: true, color: C.text1 });
  s.addNotes("The target is next-month volatility; the baseline includes VIX, which already lifts R-squared from 0.34 to 0.48. Every method is first checked on synthetic data with known regimes, then tested out of sample with proper significance tests.");

  // --- methods
  const method = async (title, intuition, how, stats, img, aspect, cap, notes, extra) => {
    const s = content(title, S3);
    txt(s, "Intuition", { x: M, y: 1.55, w: 4.2, h: 0.35, fontSize: 13, bold: true, color: C.accent4 });
    txt(s, intuition, { x: M, y: 1.9, w: 4.2, h: 1.5, fontSize: 17, color: C.text1 });
    txt(s, "How", { x: M, y: 3.5, w: 4.2, h: 0.35, fontSize: 13, bold: true, color: C.accent4 });
    txt(s, how, { x: M, y: 3.85, w: 4.2, h: 2.2, fontSize: 14 });
    const ix = 5.3, iw = W - M - ix;
    if (img) {
      const h = Math.min(iw / aspect, 3.1);
      s.addImage({ path: img, x: ix, y: 1.55, w: h * aspect, h });
      caption(s, cap, ix, 1.6 + h, iw);
    } else await extra(s, ix, 1.55, iw);
    for (const [i, [big, label, col]] of stats.entries()) {
      card(s, ix + i * (iw / 2 + 0.1), 5.0, iw / 2 - 0.1, 1.65, C.background2, `stat-${i}`);
      stat(s, ix + i * (iw / 2 + 0.1) + 0.3, 4.95, iw / 2 - 0.6, big, label, col);
    }
    s.addNotes(notes);
  };

  await method("HMM: a hidden calm or turbulent mood",
    "The market drifts between two hidden moods, each a bell curve for returns. We read off how likely it is that we're in the turbulent one.",
    "2-state Gaussian HMM, fitted by EM. P(turbulent) is filtered with the forward algorithm only: it never sees the future (no smoothing, no Viterbi).",
    [["0.97", "AUC detecting planted crises (synthetic)", C.accent1], ["−0.002", "R² change over HAR + VIX: nothing added", C.accent2]],
    IMG.hmm, 1190 / 490, "SPY and filtered P(turbulent). Dashed line: start of the test period. Correlation with log VIX: 0.75",
    "The HMM passes its sanity check easily, and its turbulent periods line up with 2008, 2011, 2020 and 2022. But its probability correlates 0.75 with VIX, and adding it changes R-squared by minus 0.002.");

  await method("Wasserstein k-means: cluster the shape of returns",
    "Two periods can have the same volatility but differently shaped moves: steady drift, or a few violent days. Cluster the distribution itself.",
    "Sort each trailing 20-day window of returns: that is its empirical distribution. In 1-D, Wasserstein-2 k-means is exactly k-means on sorted windows.",
    [["0.50 vs 0.17", "ARI vs moment k-means on synthetic regimes", C.accent1], ["+0.005", "R² over HAR + VIX, not significant after correction", C.accent2]],
    IMG.wk, 1190 / 340, "Cluster centres as sorted returns (left) and with scale removed, shape only (right)",
    "On synthetic data Wasserstein k-means recovers regimes far better than clustering on moments. On real data, shape adds half a point of R-squared, which does not survive a multiple-testing correction.");

  await method("Analog memory: have we been here before?",
    "Find the past days that looked most like today, and forecast from what happened after them.",
    "Each day is a 9-feature state (volatility at 3 horizons, trend, drawdown, VIX, stock/bond correlation, credit). kNN over the past, point-in-time: a day is visible only once its 21-day outcome is complete.",
    [["−0.016", "R² vs HAR + VIX (DM t = −2.1): it hurts", C.accent6], ["+2.0%", "R² on next-month returns, p = 0.041: a lead to test", C.accent1]],
    IMG.mem, 993 / 334, "Test period zoom: the analog forecast (orange) barely moves off HAR + VIX (blue)",
    "The memory makes the forecast worse, and gets worse as k grows. The interesting result is the placebo: on next-month returns it scores 2 percent R-squared with p of 0.04. A lead to test on independent data.");

  await method("Contrastive encoder: let a network find the regimes",
    "Instead of hand-picking features, learn an embedding of raw market windows where nearby moments sit close together.",
    "Raw 60-day windows of 7 daily series (SPY, QQQ, TLT, GLD, HYG, UUP, VIX). Dilated-conv encoder, NT-Xent loss; positive pairs are neighbouring windows in time (TNC, TS2Vec).",
    [["0.35 ± 0.09", "probe R² recovering current vol, across 3 seeds", C.accent3], ["−0.023", "R² vs HAR + VIX with embedding features", C.accent2]],
    null, 0, "",
    "A linear probe recovers current volatility with R-squared 0.35 and VIX with 0.26, varying by seed. With about 4,900 overlapping windows but only around 30 independent quarters, there isn't enough data for contrastive learning to beat hand features.",
    async (s, x, y, w) => {
      const boxes = [["60-day window", "7 series × 60 days", C.text2], ["Encoder", "dilated 1-D conv", C.accent3], ["Embedding z", "regime representation", C.accent1]];
      const bw = 2.05, gap = (w - 3 * bw) / 2;
      for (const [i, [h, sub, col]] of boxes.entries()) {
        const bx = x + i * (bw + gap);
        card(s, bx, y + 0.2, bw, 1.25, col, `enc-${i}`);
        txt(s, h, { x: bx + 0.15, y: y + 0.35, w: bw - 0.3, h: 0.45, fontSize: 16, bold: true, color: C.background1, align: "center" });
        txt(s, sub, { x: bx + 0.15, y: y + 0.82, w: bw - 0.3, h: 0.45, fontSize: 13, color: C.background1, align: "center" });
        if (i < 2) arrow(s, bx + bw + 0.1, y + 0.68, gap - 0.2, 0.3);
      }
      card(s, x, y + 1.75, w, 1.35, C.background2, "pairs");
      txt(s, [
        { text: "Training signal: ", options: { bold: true, color: C.text1 } },
        { text: "pull together windows that are neighbours in time, push apart the rest of the batch. No labels are used.", options: { breakLine: true } },
        { text: "Limit: ", options: { bold: true, color: C.text1 } },
        { text: "~4,900 windows, but only ~30 independent quarters to learn from." },
      ], { x: x + 0.3, y: y + 1.9, w: w - 0.6, h: 1.1, fontSize: 14, valign: "middle" });
    });

  // --- scorecard
  s = content("They describe regimes, but none forecasts beyond VIX", S3);
  s.addChart(pres.charts.BAR, [{ name: "Change in out-of-sample R²", labels: ["HMM", "Wasserstein shape", "Analog memory", "Contrastive encoder"], values: [-0.002, 0.005, -0.016, -0.023] }], {
    x: M, y: 1.5, w: 6.6, h: 4.7, barDir: "bar",
    chartColors: [HEX.accent1], invertedColors: [HEX.accent2],
    showTitle: true, title: "Change in R² when added to HAR + VIX", titleFontSize: 14, titleColor: HEX.dk1, titleFontFace: "+mn-lt",
    showValue: true, dataLabelFormatCode: "+0.000;−0.000", dataLabelFontSize: 12, dataLabelColor: HEX.dk2, dataLabelFontFace: "+mn-lt",
    catAxisLabelColor: HEX.dk2, catAxisLabelFontSize: 13, catAxisLabelFontFace: "+mn-lt", catAxisOrientation: "maxMin", catAxisLabelPos: "low",
    valAxisLabelColor: HEX.accent4, valAxisLabelFontSize: 11, valAxisLabelFontFace: "+mn-lt", valAxisLabelFormatCode: "0.00",
    valAxisMinVal: -0.03, valAxisMaxVal: 0.01, valGridLine: { color: "E1E5EF", size: 0.5 }, catGridLine: { style: "none" },
    showLegend: false, barGapWidthPct: 60,
  });
  const verdicts = [["HMM", "Falsified", "finds crises; adds nothing once VIX is in"], ["Shape", "Mostly falsified", "small gain, not significant"],
                    ["Memory", "Falsified", "actively hurts; return placebo is a lead"], ["Encoder", "Falsified", "at this data size"]];
  for (const [i, [m, v, why]] of verdicts.entries()) {
    const y = 1.55 + i * 0.9;
    txt(s, m, { x: 7.65, y, w: 1.4, h: 0.35, fontSize: 15, bold: true, color: C.text1 });
    txt(s, v, { x: 9.05, y, w: 3.7, h: 0.35, fontSize: 15, bold: true, color: C.accent2 });
    txt(s, why, { x: 9.05, y: y + 0.35, w: 3.7, h: 0.4, fontSize: 13 });
  }
  card(s, 7.65, 5.2, 5.08, 1.15, C.text1, "takeaway");
  txt(s, "Each method describes something real. The forward-looking part is already priced in VIX.", { x: 7.95, y: 5.3, w: 4.5, h: 0.95, fontSize: 15, color: C.background1, valign: "middle" });
  s.addNotes("No method adds significant forecasting power over HAR plus VIX. Falsifying four hypotheses cleanly is itself the finding: regime labels describe the market well, but the options market has already priced what they say about next month.");

  // --- observatory
  s = content("Live: the regime observatory", S3);
  const ow = 8.3, oh = ow * 1800 / 3200;
  s.addImage({ path: IMG.obs, x: M, y: 1.5, w: ow, h: oh });
  caption(s, "BTC, 3 Dec 2026, 12:00 UTC: the market has left its usual cloud (e1 at +4σ)", M, 1.55 + oh, ow);
  const ob = [["Same methods, live", "HMM, Wasserstein shapes and analog memory on Binance bars (10s, 1m, 1h)."],
              ["Causal by construction", "Models refit only on past data. A bar gets the same numbers live or in replay, and that is tested."],
              ["One representation", "Each bar is a particle at its 9 method outputs, projected in one fixed frame. Close = similar."]];
  for (const [i, [h, b]] of ob.entries()) {
    const y = 1.5 + i * 1.6;
    txt(s, h, { x: 9.3, y, w: 3.45, h: 0.4, fontSize: 16, bold: true, color: C.text1 });
    txt(s, b, { x: 9.3, y: y + 0.42, w: 3.45, h: 1.1, fontSize: 14 });
  }
  s.addNotes("The same methods run on live Binance data, and you can slide back to any moment and replay it with no hindsight. Live demo: ~/fe/run.sh, then open the Dec 3 view. The grey cloud is what normal looked like before; on 3 December the market moved far outside it.");

  // --- race
  s = content("3 Dec sell-off: early alarms are cheap when you're noisy", S3);
  txt(s, "First alarm relative to sell-off leg 1 (05:00 UTC), BTC 1-minute bars. BTC fell 14.6% from high to low within the window.", { x: M, y: 1.45, w: 12, h: 0.4, fontSize: 15 });
  const x0 = 3.6, x1 = 10.6, tmin = -90, tmax = 60;
  const tx = (t) => x0 + (t - tmin) / (tmax - tmin) * (x1 - x0);
  const ry0 = 2.25, rh = 0.74;
  const race = [["HMM", -66, "28.1", C.accent4], ["Representation jump", -66, "13.5", C.accent4], ["Analog memory", 21, "2.0", C.accent1], ["Wasserstein shape", 31, "1.8", C.accent3], ["Baseline (vol ratio)", 31, "2.0", C.text2]];
  txt(s, "false alarms / day", { x: 10.9, y: ry0 - 0.5, w: 1.9, h: 0.35, fontSize: 12, bold: true, color: C.accent4, align: "right" });
  for (const [i, [m, off, fa_, col]] of race.entries()) {
    const y = ry0 + i * rh;
    if (i % 2 === 0) s.addShape(pres.shapes.RECTANGLE, { x: M, y: y - 0.12, w: W - 2 * M, h: rh, fill: { color: C.background2 }, line: { color: C.background2 } });
    txt(s, m, { x: M + 0.15, y: y + 0.05, w: 2.8, h: 0.4, fontSize: 15, bold: true, color: C.text1, valign: "middle" });
    s.addShape(pres.shapes.LINE, { x: x0, y: y + 0.25, w: x1 - x0, h: 0, line: { color: C.accent5, width: 1 } });
    s.addShape(pres.shapes.OVAL, { x: tx(off) - 0.13, y: y + 0.12, w: 0.26, h: 0.26, fill: { color: col }, line: { color: col } });
    txt(s, `${off > 0 ? "+" : "−"}${Math.abs(off)} min`, { x: tx(off) + 0.2, y: y + 0.03, w: 1.2, h: 0.4, fontSize: 13, color: C.text1, valign: "middle" });
    txt(s, fa_, { x: 10.9, y: y + 0.03, w: 1.9, h: 0.4, fontSize: 18, bold: true, color: Number(fa_) > 5 ? C.accent6 : C.text1, align: "right", valign: "middle" });
  }
  const yb = ry0 + race.length * rh - 0.05;
  s.addShape(pres.shapes.LINE, { x: tx(0), y: ry0 - 0.25, w: 0, h: yb - ry0 + 0.25, line: { color: C.accent2, width: 1.5, dashType: "dash" } });
  for (const t of [-90, -60, -30, 0, 30, 60])
    txt(s, t === 0 ? "leg 1" : `${t > 0 ? "+" : ""}${t}`, { x: tx(t) - 0.5, y: yb + 0.02, w: 1.0, h: 0.3, fontSize: 11, color: t === 0 ? C.accent2 : C.accent4, align: "center" });
  card(s, M, 6.3, W - 2 * M, 0.6, C.text1, "race-takeaway");
  txt(s, "Only the analog memory beat the simple baseline, by 10 minutes. One event, so this is a case study, not a statistic.", { x: M + 0.3, y: 6.32, w: W - 2 * M - 0.6, h: 0.56, fontSize: 15, color: C.background1, valign: "middle" });
  s.addNotes("The HMM alarmed 66 minutes early, but it raises about 28 alarms a day, so an early alarm means little. The methods with about 2 false alarms a day fired after the move started: memory at 21 minutes, shape and the plain volatility baseline at 31.");

  // --- closing
  s = pres.addSlide({ masterName: "SECTION", sectionTitle: S3 });
  s.addText("What we built, and what's next", { placeholder: "title" });
  const learned = ["A trader and an ingestor that trust the exchange, not memory: reconcile, record gaps, re-anchor.", "A pipeline you can replay: raw bronze kept untouched, monitored for 9 days.", "Regime methods describe something real; the forward-looking part is already in VIX."];
  const next = ["Feed order-book features from gold into the methods.", "Gate the trader by regime; backtest with and without.", "Move the lake to ADLS Gen2 and keep everything.", "A target VIX doesn't price: stock/bond correlation."];
  const col = (x, head, items, c) => {
    txt(s, head, { x, y: 4.1, w: 5.6, h: 0.4, fontSize: 18, bold: true, color: c });
    txt(s, items.map((t, i) => ({ text: t, options: { bullet: true, breakLine: i < items.length - 1 } })), { x, y: 4.55, w: 5.6, h: 2.4, fontSize: 15, color: C.accent5, paraSpaceAfter: 6 });
  };
  col(M, "Built", learned, C.accent1);
  col(6.9, "Next", next, C.accent2);

  await pres.writeFile({ fileName: OUT });
  await applyTheme(OUT, THEME);
  console.log("written", OUT);
})();
