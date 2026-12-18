// 界面冒烟测试（开发期用，不参与运行时）：真实浏览器里跑主流程 + 抓 JS 报错。
// 用法：先起 mock 服务（PORT=8010 LLM_MOCK=1），再 node scripts/ui_smoke.js
// 注意：会改动 mock 数据，跑前备份 data/，跑后还原。
const { spawn } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const PORT = process.env.PORT || "8010";
const BASE = `http://127.0.0.1:${PORT}`;
const DEBUG_PORT = 9335;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function getJson(url) {
  const res = await fetch(url);
  return res.json();
}

function connect(wsUrl, onEvent) {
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
      } else if (msg.method && onEvent) {
        onEvent(msg);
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
  const res = await cdp.send("Runtime.evaluate", { expression, awaitPromise, returnByValue: true });
  if (res.exceptionDetails) throw new Error(res.exceptionDetails.text || "JS 异常");
  return res.result.value;
}

async function waitFor(cdp, expression, timeout = 20000) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    if (await evaluate(cdp, `Boolean(${expression})`)) return true;
    await sleep(200);
  }
  throw new Error("等待超时：" + expression);
}

async function main() {
  const errors = [];
  const failed = [];
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "edge-smoke-"));
  const edge = spawn(
    EDGE,
    [
      "--headless=new", `--remote-debugging-port=${DEBUG_PORT}`, `--user-data-dir=${profile}`,
      "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--window-size=1280,900", "about:blank",
    ],
    { stdio: "ignore" }
  );
  let version;
  for (let i = 0; i < 50; i++) {
    try { version = await getJson(`http://127.0.0.1:${DEBUG_PORT}/json/version`); break; } catch { await sleep(250); }
  }
  if (!version) throw new Error("Edge 调试端口没起来");
  const browser = await connect(version.webSocketDebuggerUrl);
  const tab = await browser.send("Target.createTarget", { url: "about:blank" });
  const list = await getJson(`http://127.0.0.1:${DEBUG_PORT}/json/list`);
  const target = list.find((item) => item.id === tab.targetId);
  const onEvent = (msg) => {
    if (msg.method === "Runtime.exceptionThrown") {
      const d = msg.params.exceptionDetails;
      errors.push(d.exception?.description || d.text || "exception");
    } else if (msg.method === "Log.entryAdded" && msg.params.entry.level === "error") {
      errors.push(msg.params.entry.text);
    } else if (msg.method === "Network.responseReceived" && msg.params.response.status >= 400) {
      failed.push(`${msg.params.response.status} ${msg.params.response.url}`);
    }
  };
  const cdp = await connect(target.webSocketDebuggerUrl, onEvent);
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("DOM.enable");
  await cdp.send("Log.enable");
  await cdp.send("Network.enable");
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });
  await cdp.send("Page.navigate", { url: BASE + "/" });
  await waitFor(cdp, `document.querySelectorAll(".steps button[data-tab]").length >= 8`);
  await sleep(800);

  async function setFiles(selector, files) {
    const doc = await cdp.send("DOM.getDocument", { depth: 1 });
    const node = await cdp.send("DOM.querySelector", { nodeId: doc.root.nodeId, selector });
    if (!node.nodeId) throw new Error("找不到文件输入框：" + selector);
    await cdp.send("DOM.setFileInputFiles", { nodeId: node.nodeId, files });
    // CDP 设置文件不一定会触发 change，补发一次让页面自己的 handler 跑起来
    await evaluate(cdp, `document.querySelector(${JSON.stringify(selector)}).dispatchEvent(new Event("change", { bubbles: true }))`);
  }

  const results = [];
  async function step(name, fn) {
    try {
      await fn();
      results.push(["PASS", name]);
      console.log("PASS", name);
    } catch (err) {
      results.push(["FAIL", name + " :: " + err.message]);
      console.log("FAIL", name, "::", err.message);
    }
  }

  await step("八个页签都能切换", async () => {
    for (const tabName of ["profile", "plan", "chat", "checkin", "memory", "note", "tutors", "quiz"]) {
      await evaluate(cdp, `document.querySelector('.steps button[data-tab="${tabName}"]').click()`);
      await sleep(350);
      const shown = await evaluate(cdp, `!document.querySelector("#tab-${tabName}").hidden`);
      if (!shown) throw new Error(tabName + " 面板没显示");
    }
  });

  await step("提问（mock 流式）", async () => {
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="chat"]').click()`);
    await evaluate(
      cdp,
      `(() => { const q = document.querySelector("#question"); q.value = "高数极限学不会，还担心考研方向，最近很焦虑"; q.dispatchEvent(new Event("input", { bubbles: true })); document.querySelector("#ask").click(); return true; })()`
    );
    await waitFor(cdp, `document.querySelector("#chat-result").textContent.includes("次调用")`, 30000);
    await sleep(600);
    const text = await evaluate(cdp, `document.querySelector("#chat-result").textContent`);
    if (text.includes("该角色失败") || text.includes("出错")) throw new Error("回答中出现失败：" + text.slice(0, 120));
    const blocks = await evaluate(cdp, `document.querySelectorAll("#chat-result .role-block").length`);
    if (blocks < 2) throw new Error("角色块少于 2：" + blocks);
  });

  await step("同一问题命中缓存", async () => {
    await evaluate(
      cdp,
      `(() => { const q = document.querySelector("#question"); q.value = "高数极限学不会，还担心考研方向，最近很焦虑"; q.dispatchEvent(new Event("input", { bubbles: true })); document.querySelector("#ask").click(); return true; })()`
    );
    await waitFor(cdp, `document.querySelector("#chat-result").textContent.includes("命中缓存")`, 30000);
  });

  await step("填 API Key 弹厂商推荐浮窗", async () => {
    await evaluate(cdp, `document.querySelector("#user-key").focus()`);
    await waitFor(cdp, `!document.querySelector("#key-recs").hidden && document.querySelector("#key-recs").textContent.includes("DeepSeek")`, 5000);
    const recTxt = await evaluate(cdp, `document.querySelector("#key-recs").textContent`);
    if (!recTxt.includes("通义") || !recTxt.includes("智谱") || !recTxt.includes("Kimi")) throw new Error("推荐厂商内容不完整");
    await evaluate(cdp, `document.querySelector("#key-recs-close").click()`);
    await waitFor(cdp, `document.querySelector("#key-recs").hidden`);
    await evaluate(cdp, `document.querySelector("#key-recs-btn").click()`);
    await waitFor(cdp, `!document.querySelector("#key-recs").hidden`);
    await evaluate(cdp, `document.querySelector("#key-recs-btn").click()`);
    await waitFor(cdp, `document.querySelector("#key-recs").hidden`);
  });

  await step("补充信息（合并调用 + 计划变化）", async () => {
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="note"]').click()`);
    await evaluate(
      cdp,
      `(() => { const t = document.querySelector("#note-text"); t.value = "这周时间少，每天只有 1 小时，目标院校缩到两所了，极限定义还是没感觉"; t.dispatchEvent(new Event("input", { bubbles: true })); document.querySelector("#save-note").click(); return true; })()`
    );
    await waitFor(cdp, `document.querySelector("#note-result").textContent.includes("画像") && document.querySelector("#note-result").textContent.length > 20`, 30000);
    await sleep(400);
    const text = await evaluate(cdp, `document.querySelector("#note-result").textContent`);
    if (!text.includes("画像更新") || !text.includes("计划已更新")) throw new Error("补充结果异常：" + text.slice(0, 160));
  });

  await step("生成计划", async () => {
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="plan"]').click()`);
    await evaluate(cdp, `document.querySelector("#gen-plan").click()`);
    await waitFor(cdp, `document.querySelector("#plan-box").textContent.length > 50 && !document.querySelector("#plan-box").textContent.includes("生成中")`, 30000);
    const disabled = await evaluate(cdp, `document.querySelector("#gen-plan").disabled`);
    if (disabled) throw new Error("生成计划按钮没恢复可点");
  });

  await step("打卡", async () => {
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="checkin"]').click()`);
    await evaluate(
      cdp,
      `(() => { document.querySelector("#minutes").value = "40"; document.querySelector("#note").value = "等价无穷小加减法不敢用"; document.querySelector("#check").click(); return true; })()`
    );
    await waitFor(cdp, `document.querySelector("#checkin-result .entry")`, 30000);
  });

  await step("记忆页加载", async () => {
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="memory"]').click()`);
    await waitFor(cdp, `document.querySelectorAll("#memory-box .mgroup").length > 0`, 20000);
  });

  await step("导师页流式提问", async () => {
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="tutors"]').click()`);
    await waitFor(cdp, `document.querySelectorAll(".tutor-card").length > 0`, 15000);
    await evaluate(
      cdp,
      `(() => { document.querySelector(".tutor-pick").click(); const q = document.querySelector("#tutor-question"); q.value = "极限 0/0 型怎么约分？等价无穷小什么时候不能直接替换？"; q.dispatchEvent(new Event("input", { bubbles: true })); document.querySelector("#ask-tutor").click(); return true; })()`
    );
    await waitFor(cdp, `document.querySelector("#tutor-result .card") && document.querySelector("#tutor-result").textContent.includes("这次记住的关键词")`, 30000);
    const disabled = await evaluate(cdp, `document.querySelector("#ask-tutor").disabled`);
    if (disabled) throw new Error("导师提问按钮没恢复可点");
  });

  await step("上传附件：补充信息取文 + 导师识图/文档", async () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ai-tutor-ui-"));
    const txtPath = path.join(tmp, "笔记.txt");
    fs.writeFileSync(txtPath, "极限定义没看懂，约分总出错", "utf8");
    const pngPath = path.join(__dirname, "..", "docs", "assets", "quiz.png");
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="note"]').click()`);
    await sleep(350);
    await setFiles("#note-file", [txtPath]);
    await waitFor(cdp, `document.querySelector("#note-text").value.includes("【文档：笔记.txt】")`, 20000);
    const noteVal = await evaluate(cdp, `document.querySelector("#note-text").value`);
    if (!noteVal.includes("极限定义没看懂")) throw new Error("补充信息没有取到文档文字");
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="tutors"]').click()`);
    await waitFor(cdp, `document.querySelectorAll(".tutor-card").length > 0`, 15000);
    await setFiles("#tutor-images", [pngPath]);
    await setFiles("#tutor-files", [txtPath]);
    await waitFor(cdp, `document.querySelectorAll("#tutor-attach-list .attach-chip").length >= 2`, 10000);
    await evaluate(cdp, `document.querySelector(".tutor-pick").click()`);
    await evaluate(
      cdp,
      `(() => { const q = document.querySelector("#tutor-question"); q.value = "帮我看看这张图和这份笔记"; q.dispatchEvent(new Event("input", { bubbles: true })); document.querySelector("#ask-tutor").click(); return true; })()`
    );
    await waitFor(cdp, `document.querySelector("#tutor-result").textContent.includes("随附材料")`, 30000);
    const res = await evaluate(cdp, `document.querySelector("#tutor-result").textContent`);
    if (!res.includes("quiz.png") || !res.includes("笔记.txt")) throw new Error("导师结果没有显示附件名：" + res.slice(0, 120));
  });

  await step("04 对话上传图片/文档（mock 流式）", async () => {
    const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "ai-tutor-ui-chat-"));
    const txtPath = path.join(tmp, "资料.txt");
    fs.writeFileSync(txtPath, "极限定义没看懂，约分总出错", "utf8");
    const pngPath = path.join(__dirname, "..", "docs", "assets", "quiz.png");
    await evaluate(cdp, `document.querySelector('.steps button[data-tab="chat"]').click()`);
    await sleep(400);
    await setFiles("#chat-images", [pngPath]);
    await setFiles("#chat-files", [txtPath]);
    await waitFor(cdp, `document.querySelectorAll("#chat-attach-list .attach-chip").length >= 2`, 10000);
    await evaluate(
      cdp,
      `(() => { const q = document.querySelector("#question"); q.value = "帮我看看这张图和这份资料"; q.dispatchEvent(new Event("input", { bubbles: true })); document.querySelector("#ask").click(); return true; })()`
    );
    await waitFor(cdp, `document.querySelector("#chat-result").textContent.includes("随附材料")`, 30000);
    const res = await evaluate(cdp, `document.querySelector("#chat-result").textContent`);
    if (!res.includes("quiz.png") || !res.includes("资料.txt")) throw new Error("主对话没有显示附件：" + res.slice(0, 120));
    const blocks = await evaluate(cdp, `document.querySelectorAll("#chat-result .role-block").length`);
    if (blocks < 1) throw new Error("主对话没有回答");
  });

  await step("自定义确认框 + toast", async () => {
    await evaluate(cdp, `window.__confirmResult = null; askConfirm("冒烟测试：确认？").then((v) => { window.__confirmResult = v; }); true`);
    await waitFor(cdp, `document.querySelector(".confirm-overlay")`);
    await evaluate(cdp, `document.querySelector(".confirm-actions .ghost").click()`);
    await waitFor(cdp, `window.__confirmResult === false`);
    await evaluate(cdp, `toast("冒烟测试提示", "error"); true`);
    await waitFor(cdp, `document.querySelector("#toast-wrap .toast")`);
  });

  await step("手机端导航「更多」", async () => {
    await cdp.send("Emulation.setDeviceMetricsOverride", { width: 390, height: 800, deviceScaleFactor: 1, mobile: true });
    await cdp.send("Page.navigate", { url: BASE + "/#tutors" });
    await waitFor(cdp, `document.querySelector("#more-tabs") && getComputedStyle(document.querySelector("#more-tabs")).display !== "none"`);
    const hiddenTabs = await evaluate(cdp, `getComputedStyle(document.querySelector('.steps button[data-tab="note"]')).display === "none" && getComputedStyle(document.querySelector('.steps button[data-tab="tutors"]')).display === "none"`);
    if (!hiddenTabs) throw new Error("手机端 07/08 没隐藏");
    await evaluate(cdp, `document.querySelector("#more-tabs").click()`);
    await waitFor(cdp, `!document.querySelector("#more-menu").hidden`);
    await evaluate(cdp, `document.querySelector('#more-menu button[data-tab="note"]').click()`);
    await waitFor(cdp, `!document.querySelector("#tab-note").hidden && document.querySelector("#more-menu").hidden`);
    const overflow = await evaluate(cdp, `document.documentElement.scrollWidth - document.documentElement.clientWidth`);
    if (overflow > 2) throw new Error("手机端横向溢出 " + overflow + "px");
  });

  console.log("\n结果：", results.filter((r) => r[0] === "PASS").length, "通过 /", results.length);
  if (errors.length) console.log("JS 报错：\n" + [...new Set(errors)].join("\n"));
  if (failed.length) console.log("HTTP 失败：\n" + [...new Set(failed)].join("\n"));
  cdp.close();
  browser.close();
  edge.kill();
  if (results.some((r) => r[0] === "FAIL") || errors.length || failed.length) process.exit(1);
}

main().catch((err) => { console.error(err); process.exit(1); });
