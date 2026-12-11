// node pdf.mjs  →  prints report.html to ../regime_detection_report.pdf with headless Chrome
import { spawn } from "node:child_process";
import { writeFileSync, mkdtempSync, rmSync } from "node:fs";
const here = new URL(".", import.meta.url).pathname;
const src = `file://${here}report.html`, out = `${here}../regime_detection_report.pdf`;
const dir = mkdtempSync("/tmp/claude-1000/prof-");
const port = 9400 + Math.floor(Math.random() * 400);
const ch = spawn("google-chrome", ["--headless=new", `--user-data-dir=${dir}`, `--remote-debugging-port=${port}`, "--allow-file-access-from-files", "about:blank"], { stdio: "ignore" });
let tgt; for (let i = 0; i < 50 && !tgt; i++) { await new Promise(r => setTimeout(r, 200)); try { tgt = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"); } catch {} }
const ws = new WebSocket(tgt.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { pend.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
await send("Page.enable"); await send("Runtime.enable");
await send("Page.navigate", { url: src });
await new Promise(r => setTimeout(r, 1500));
await send("Runtime.evaluate", { expression: "document.fonts.ready.then(() => 1)", awaitPromise: true });
const r = await send("Page.printToPDF", { printBackground: true, preferCSSPageSize: true, displayHeaderFooter: false });
if (!r.result) { console.error(JSON.stringify(r.error)); process.exit(1); }
writeFileSync(out, Buffer.from(r.result.data, "base64"));
console.log("written", out);
ch.kill(); setTimeout(() => { try { rmSync(dir, { recursive: true, force: true }); } catch {} process.exit(0); }, 500);
