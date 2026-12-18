// 用 Edge 无头 + CDP 截界面图（仅开发期用，不参与运行时）。
// 用法：node scripts/shot.js <scenario> <out.png>
// 场景：quiz profile plan chat checkin memory note
// 需要先在 8010 端口起服务（可用 PORT 覆盖）。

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
  throw new Error("等待超时：" + expression);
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
  if (!version) throw new Error("Edge 调试端口没起来");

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

  await cdp.send("Page.navigate", { url: `${BASE}/#${scenario}` });
  await sleep(1500);

  if (scenario === "chat") {
    await evaluate(
      cdp,
      `(() => {
        const box = document.querySelector("#question");
        box.value = "高数极限学不会，还担心考研方向，最近很焦虑";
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
        document.querySelector("#note").value = "等价无穷小加减法不敢用";
        document.querySelector("#check").click();
        return true;
      })()`
    );
    await waitFor(cdp, `document.querySelector("#checkin-result .entry")`, 30000);
    await sleep(800);
    await evaluate(cdp, `window.scrollTo(0, 0)`);
  } else if (scenario === "note") {
    await evaluate(
      cdp,
      `(() => {
        document.querySelector("#note-text").value = "这周时间少，每天只有 1 小时，目标院校缩到两所了；极限定义看得懂，ε-δ 还是没感觉";
        document.querySelector("#note-text").dispatchEvent(new Event("input", { bubbles: true }));
        document.querySelector("#save-note").click();
        return true;
      })()`
    );
    await waitFor(cdp, `document.querySelector("#note-result .entry")`, 30000);
    await sleep(1000);
    await evaluate(cdp, `window.scrollTo(0, 0)`);
  } else if (scenario === "tutors") {
    await waitFor(cdp, `document.querySelectorAll(".tutor-card").length > 0`, 15000);
    await evaluate(
      cdp,
      `(() => {
        document.querySelector(".tutor-pick").click();
        const q = document.querySelector("#tutor-question");
        q.value = "极限 0/0 型怎么约分？等价无穷小在什么情况下不能直接替换？";
        q.dispatchEvent(new Event("input", { bubbles: true }));
        document.querySelector("#ask-tutor").click();
        return true;
      })()`
    );
    await waitFor(cdp, `document.querySelector("#tutor-result .card")`, 30000);
    await sleep(800);
    await evaluate(cdp, `window.scrollTo(0, 0)`);
  } else if (scenario === "memory") {
    await evaluate(cdp, `document.querySelector('[data-tab="memory"]').click()`);
    await waitFor(cdp, `document.querySelectorAll(".mgroup").length > 0`, 15000);
    await sleep(500);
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
