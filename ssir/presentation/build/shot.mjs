// node shot.mjs <url> <out.png> <waitSec> <width> <height>
import { spawn } from "node:child_process";
import { writeFileSync, mkdtempSync, rmSync } from "node:fs";
const [url, out, wait, W = "1600", H = "900"] = process.argv.slice(2);
const dir = mkdtempSync(new URL("./prof-", import.meta.url).pathname);
const port = 9400 + Math.floor(Math.random() * 400);
const ch = spawn("google-chrome", ["--headless=new", `--user-data-dir=${dir}`, "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
  `--window-size=${W},${H}`, `--remote-debugging-port=${port}`, "about:blank"], { stdio: "ignore" });
let tgt; for (let i = 0; i < 50 && !tgt; i++) { await new Promise(r => setTimeout(r, 200)); try { tgt = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(t => t.type === "page"); } catch {} }
const ws = new WebSocket(tgt.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pend = new Map();
ws.onmessage = (e) => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m.result); pend.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { pend.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
await send("Page.enable");
await send("Emulation.setDeviceMetricsOverride", { width: +W, height: +H, deviceScaleFactor: 2, mobile: false });
await send("Page.navigate", { url });
await new Promise(r => setTimeout(r, +wait * 1000));
const shot = await send("Page.captureScreenshot", { format: "png" });
writeFileSync(out, Buffer.from(shot.data, "base64"));
ch.kill(); setTimeout(() => { try { rmSync(dir, { recursive: true, force: true }); } catch {} process.exit(0); }, 500);
