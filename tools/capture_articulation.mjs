// Render the mouth-shape figures (assets/articulation/*.webp) with CHIMERA.
//
// CHIMERA (https://chimera.audio, MIT) draws a midsagittal head whose
// tongue, lips, jaw and soft palate follow its articulator state. Before the
// audio engine starts, the head shows the store's target pose as is, so
// setting a pose and taking a screenshot gives a still of that pose.
//
// The store is not exported; its actions are found through the React fiber
// tree by their property names (setArtic, setView, setMode). That reaches
// into the site's internals, so this is a one-off asset generator: the
// committed images are what the app uses, and nothing runs at app time.
//
//   node tools/capture_articulation.mjs [path/to/chrome.exe]
//
// Needs Node 22+ (global WebSocket) and a local Chrome. Poses come from
// assets/articulation/poses.json.

import { spawn } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = join(dirname(fileURLToPath(import.meta.url)), "..");
const OUT = join(ROOT, "assets", "articulation");
const POSES = JSON.parse(readFileSync(join(OUT, "poses.json"), "utf8"));
const CHROME = process.argv[2] ?? "C:/Program Files/Google/Chrome/Application/chrome.exe";
const URL = "https://www.chimera.audio/";
const PORT = 9339;
// CSS-pixel layout the crop was chosen on; the figure is the oral cavity
// from the soft palate to the lips
const VIEW = { width: 800, height: 609, deviceScaleFactor: 2 };
const CLIP = { x: 340, y: 288, width: 192, height: 164 };

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function json(path) {
  for (let i = 0; i < 50; i++) {
    try {
      return await (await fetch(`http://127.0.0.1:${PORT}${path}`)).json();
    } catch {
      await sleep(200);
    }
  }
  throw new Error("Chrome did not open its debugging port");
}

function connect(wsUrl) {
  const ws = new WebSocket(wsUrl);
  let id = 0;
  const pending = new Map();
  ws.onmessage = (e) => {
    const msg = JSON.parse(e.data);
    if (msg.id && pending.has(msg.id)) {
      const { resolve, reject } = pending.get(msg.id);
      pending.delete(msg.id);
      msg.error ? reject(new Error(msg.error.message)) : resolve(msg.result);
    }
  };
  const send = (method, params = {}) =>
    new Promise((resolve, reject) => {
      pending.set(++id, { resolve, reject });
      ws.send(JSON.stringify({ id, method, params }));
    });
  return new Promise((resolve) => (ws.onopen = () => resolve({ send, close: () => ws.close() })));
}

async function evaluate(cdp, expression) {
  const r = await cdp.send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description ?? "evaluate failed");
  return r.result.value;
}

// finds the zustand store's actions among the hooks' state and props
const FIND_ACTIONS = `(() => {
  const rootEl = document.getElementById("root");
  const key = rootEl && Object.keys(rootEl).find((k) => k.startsWith("__reactContainer"));
  if (!key) return [];
  const want = new Set(["setArtic", "setView", "setMode"]);
  const found = {};
  const seen = new Set();
  const scan = (v, depth) => {
    if (!v || depth > 3 || seen.has(v)) return;
    if (typeof v === "function") { if (want.has(v.name) && !found[v.name]) found[v.name] = v; return; }
    if (typeof v !== "object") return;
    seen.add(v);
    for (const k of Object.keys(v)) { try { scan(v[k], depth + 1); } catch {} }
  };
  const stack = [rootEl[key]];
  while (stack.length) {
    const f = stack.pop();
    if (!f) continue;
    for (let h = f.memoizedState, i = 0; h && typeof h === "object" && i < 40; h = h.next, i++) {
      scan(h.memoizedState, 0);
      scan(h.queue, 0);
    }
    scan(f.memoizedProps, 0);
    if (f.child) stack.push(f.child);
    if (f.sibling) stack.push(f.sibling);
  }
  window.__poseActions = found;
  return Object.keys(found);
})()`;

async function main() {
  const profile = mkdtempSync(join(tmpdir(), "chimera-capture-"));
  const chrome = spawn(CHROME, [
    "--headless=new", `--remote-debugging-port=${PORT}`, `--user-data-dir=${profile}`,
    "--no-first-run", "--hide-scrollbars", "about:blank",
  ], { stdio: "ignore" });
  try {
    await json("/json/version");
    const page = (await json("/json/list")).find((t) => t.type === "page");
    const cdp = await connect(page.webSocketDebuggerUrl);
    await cdp.send("Emulation.setDeviceMetricsOverride", { ...VIEW, mobile: false });
    await cdp.send("Page.enable");
    await cdp.send("Page.navigate", { url: URL });

    let actions = [];
    for (let i = 0; i < 60 && actions.length < 3; i++) {
      await sleep(500);
      actions = await evaluate(cdp, FIND_ACTIONS).catch(() => []);
    }
    if (actions.length < 3) throw new Error(`store actions not found (got: ${actions.join(", ")})`);

    await evaluate(cdp, `(() => {
      const a = window.__poseActions;
      a.setMode("play");
      a.setView({ grid: false, calipers: false, pressure: false, particles: false, threeD: false });
    })()`);
    await sleep(800);

    for (const [name, pose] of Object.entries(POSES.poses)) {
      await evaluate(cdp, `window.__poseActions.setArtic(${JSON.stringify(pose.artic)}, ${pose.tipFree})`);
      await sleep(600); // a few animation frames; the head draws the pose directly
      const shot = await cdp.send("Page.captureScreenshot", { format: "webp", quality: 90, clip: { ...CLIP, scale: 1 } });
      writeFileSync(join(OUT, `${name}.webp`), Buffer.from(shot.data, "base64"));
      console.log(`${name}.webp  [${pose.ipa}]`);
    }
    cdp.close();
  } finally {
    chrome.kill();
    await sleep(500);
    try { rmSync(profile, { recursive: true, force: true }); } catch {}
  }
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
