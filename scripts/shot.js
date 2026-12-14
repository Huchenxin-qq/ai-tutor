// 鐢?Edge 鏃犲ご + CDP 鎴晫闈㈠浘锛堜粎寮€鍙戞湡鐢紝涓嶅弬涓庤繍琛屾椂锛夈€?// 鐢ㄦ硶锛歯ode tools/shot.js <scenario> <out.png>
// 鍦烘櫙锛歲uiz profile plan chat checkin memory radar timeline
// 闇€瑕佸厛鍦ㄥ悓涓€绔彛璧锋湇鍔★紙榛樿 8010锛屽彲鐢?PORT 瑕嗙洊锛夈€?
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const PORT = process.env.PORT || "8010";
const BASE = `http://127.0.0.1:${PORT}`;
const DEBUG_PORT = 9333;

const scenario = process.argv[2] || "quiz";
const out = path.resolve(process.argv[3] || `shot-${scenario}.png`);

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function getJson(url) {
  const res = await fetch(url);
  return res.json();
}

function connect(wsUrl) {
  return new Promise((resolve, reject) => {
    const ws = new WebSocket(wsUrl);
    let seq = 0;
    const pending = new Map();
    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.id && pending.has(msg.id)) {
        const { ok, fail } = pending.get(msg.id);
        pending.delete(msg.id);
        msg.error ? fail(new Error(JSON.stringify(msg.error))) : ok(msg.result);
      }
    };
    ws.onerror = (event) => reject(new Error("ws error " + (event.message || "")));
    ws.onopen = () =>
      resolve({
        send(method, params = {}) {
          const id = ++seq;
          return new Promise((ok, fail) => {
            pending.set(id, { ok, fail });
            ws.send(JSON.stringify({ id, method, params }));
          });
        },
        close: () => ws.close(),
      });
  });
}

async function evaluate(cdp, expression, awaitPromise = false) {
  const res = await cdp.send("Runtime.evaluate", {
    expression,
    awaitPromise,
    returnByValue: true,
  });
  if (res.exceptionDetails) throw new Error(res.exceptionDetails.text);
  return res.result.value;
}

async function waitFor(cdp, expression, timeout = 15000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await evaluate(cdp, `Boolean(${expression})`)) return true;
    await sleep(250);
  }
  throw new Error("绛夊緟瓒呮椂锛? + expression);
}

async function main() {
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "edge-shot-"));
  const edge = spawn(
    EDGE,
    [
      "--headless=new",
      `--remote-debugging-port=${DEBUG_PORT}`,
      `--user-data-dir=${profile}`,
      "--disable-gpu",
      "--hide-scrollbars",
      "--no-first-run",
      "--window-size=1280,1600",
      "about:blank",
    ],
    { stdio: "ignore" }
  );

  let version;
  for (let i = 0; i < 40; i++) {
    try {
      version = await getJson(`http://127.0.0.1:${DEBUG_PORT}/json/version`);
      break;
    } catch {
      await sleep(250);
    }
  }
  if (!version) throw new Error("Edge 璋冭瘯绔彛娌¤捣鏉?);

  const browser = await connect(version.webSocketDebuggerUrl);
  const tab = await browser.send("Target.createTarget", { url: "about:blank" });
  const list = await getJson(`http://127.0.0.1:${DEBUG_PORT}/json/list`);
  const target = list.find((item) => item.id === tab.targetId);
  const cdp = await connect(target.webSocketDebuggerUrl);

  await cdp.send("Page.enable");
  await cdp.send("Emulation.setDeviceMetricsOverride", {
    width: 1280,
    height: 1600,
    deviceScaleFactor: 2,
    mobile: false,
  });

  const hash = ["chat", "checkin", "memory", "radar", "timeline"].includes(scenario) ? scenario : scenario;
  await cdp.send("Page.navigate", { url: `${BASE}/#${hash}` });
  await sleep(1500);

  if (scenario === "chat") {
    await evaluate(
      cdp,
      `(() => {
        const box = document.querySelector("#question");
        box.value = "楂樻暟鏋侀檺瀛︿笉浼氾紝杩樻媴蹇冭€冪爺鏂瑰悜锛屾渶杩戝緢鐒﹁檻";
        box.dispatchEvent(new Event("input", { bubbles: true }));
        document.querySelector("#ask").click();
        return true;
      })()`
    );
    await waitFor(cdp, `document.querySelectorAll(".role-block").length >= 3`, 30000);
    await sleep(800);
    await evaluate(cdp, `window.scrollTo(0, 0)`);
  } else if (scenario === "checkin") {
    await evaluate(
      cdp,
      `(() => {
        document.querySelector("#minutes").value = "40";
        document.querySelector("#note").value = "绛変环鏃犵┓灏忓姞鍑忔硶涓嶆暍鐢?;
        document.querySelector("#check").click();
        return true;
      })()`
    );
    await waitFor(cdp, `document.querySelector("#checkin-result .entry")`, 30000);
    await sleep(800);
    await evaluate(cdp, `window.scrollTo(0, 0)`);
  } else if (scenario === "memory") {
    await evaluate(cdp, `document.querySelector('[data-tab="memory"]').click()`);
    await waitFor(cdp, `document.querySelectorAll(".mgroup").length > 0`, 15000);
    await sleep(500);
  } else if (scenario === "radar" || scenario === "timeline") {
    await evaluate(cdp, `document.querySelector('[data-tab="checkin"]').click()`);
    await waitFor(cdp, `document.querySelector("#radar") || document.querySelector("#timeline")`, 15000);
    await sleep(700);
    await evaluate(
      cdp,
      `(() => {
        const el = document.querySelector("#${scenario}");
        el.scrollIntoView({ block: "center" });
        return true;
      })()`
    );
    await sleep(400);
  } else {
    await evaluate(cdp, `document.querySelector('[data-tab="${scenario}"]').click()`);
    await sleep(1200);
  }

  const shot = await cdp.send("Page.captureScreenshot", { format: "png", fromSurface: true });
  fs.writeFileSync(out, Buffer.from(shot.data, "base64"));
  console.log("saved", out);
  cdp.close();
  browser.close();
  edge.kill();
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

