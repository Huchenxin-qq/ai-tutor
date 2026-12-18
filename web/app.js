const state = {
  questions: [], profile: null, plan: null, mastery: [], mock: true,
  model: "deepseek-chat", rating: "半懂",
  tutors: [], tutorSkills: [], activeTutor: null, roleMemory: [], personas: [],
  caps: null, noteFiles: [], tutorImages: [], tutorFiles: [], chatImages: [], chatFiles: [],
};

const $ = (sel) => document.querySelector(sel);

const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
  "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
}[c]));

function toast(message, kind = "info") {
  const wrap = document.getElementById("toast-wrap");
  if (!wrap) return;
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = message;
  wrap.appendChild(el);
  requestAnimationFrame(() => el.classList.add("show"));
  setTimeout(() => { el.classList.remove("show"); setTimeout(() => el.remove(), 300); }, 3200);
}

function askConfirm(message) {
  return new Promise((resolve) => {
    const overlay = document.createElement("div");
    overlay.className = "confirm-overlay";
    const box = document.createElement("div");
    box.className = "confirm-box";
    const p = document.createElement("p");
    p.textContent = message;
    const row = document.createElement("div");
    row.className = "confirm-actions";
    const cancel = document.createElement("button");
    cancel.type = "button";
    cancel.className = "ghost";
    cancel.textContent = "取消";
    const ok = document.createElement("button");
    ok.type = "button";
    ok.className = "primary";
    ok.textContent = "确定";
    const close = (value) => { overlay.remove(); resolve(value); };
    cancel.addEventListener("click", () => close(false));
    ok.addEventListener("click", () => close(true));
    overlay.addEventListener("click", (e) => { if (e.target === overlay) close(false); });
    row.append(cancel, ok);
    box.append(p, row);
    overlay.appendChild(box);
    document.body.appendChild(overlay);
    ok.focus();
  });
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const s = String(reader.result || "");
      resolve(s.includes(",") ? s.slice(s.indexOf(",") + 1) : s);
    };
    reader.onerror = () => reject(new Error("读取文件失败"));
    reader.readAsDataURL(file);
  });
}

async function extractNoteFiles(fileList) {
  const msg = $("#note-file-msg");
  const ta = $("#note-text");
  const files = Array.from(fileList || []);
  if (!files.length) return;
  for (const f of files) {
    if (f.size > 20 * 1024 * 1024) {
      msg.className = "msg error";
      msg.textContent = `《${f.name}》超过 20MB，换小一点的文件`;
      continue;
    }
    msg.className = "msg";
    msg.textContent = `正在识别《${f.name}》…`;
    try {
      const b64 = await fileToBase64(f);
      const res = await api("/api/extract", { name: f.name, data: b64 });
      const block = `【文档：${res.name}】\n${res.text}`;
      ta.value = (ta.value.trim() ? ta.value.replace(/\s+$/, "") + "\n\n" : "") + block;
      ta.dispatchEvent(new Event("input", { bubbles: true }));
      const how = res.method === "ocr" ? "OCR" : res.method === "mock" ? "mock 示例" : "本地解析";
      msg.textContent = `已提取《${res.name}》${res.chars} 字（${how}）${res.truncated ? "，过长已截断" : ""}，已填入输入框，可再编辑后保存`;
    } catch (err) {
      msg.className = "msg error";
      msg.textContent = `《${f.name}》识别失败：${err.message}`;
    }
  }
}

function renderTutorAttachments() {
  const box = $("#tutor-attach-list");
  if (!box) return;
  const items = [
    ...state.tutorImages.map((f, i) => ({ kind: "image", f, i })),
    ...state.tutorFiles.map((f, i) => ({ kind: "file", f, i })),
  ];
  box.innerHTML = items.map((it) =>
    `<span class="chip attach-chip" data-kind="${it.kind}" data-i="${it.i}" title="点击移除">${it.kind === "image" ? "🖼 " : "📄 "}${esc(it.f.name)} ×</span>`
  ).join("");
  box.querySelectorAll(".attach-chip").forEach((el) => {
    el.addEventListener("click", () => {
      const i = Number(el.dataset.i);
      if (el.dataset.kind === "image") state.tutorImages.splice(i, 1);
      else state.tutorFiles.splice(i, 1);
      renderTutorAttachments();
    });
  });
}

function renderChatAttachments() {
  const box = $("#chat-attach-list");
  if (!box) return;
  const items = [
    ...state.chatImages.map((f, i) => ({ kind: "image", f, i })),
    ...state.chatFiles.map((f, i) => ({ kind: "file", f, i })),
  ];
  box.innerHTML = items.map((it) =>
    `<span class="chip attach-chip" data-kind="${it.kind}" data-i="${it.i}" title="点击移除">${it.kind === "image" ? "🖼 " : "📄 "}${esc(it.f.name)} ×</span>`
  ).join("");
  box.querySelectorAll(".attach-chip").forEach((el) => {
    el.addEventListener("click", () => {
      const i = Number(el.dataset.i);
      if (el.dataset.kind === "image") state.chatImages.splice(i, 1);
      else state.chatFiles.splice(i, 1);
      renderChatAttachments();
    });
  });
}

function renderTutorCaps() {
  const c = state.caps || {};
  let text;
  if (state.mock) {
    text = "当前是 mock 模式：图片/文档只做演示，不真正识别；配上 Key 后按 API 能力启用。";
  } else if (c.deepseek) {
    text = "当前 API：DeepSeek 官方接口 —— 支持图片识图（deepseek-flash）与文档文件解析（PDF/Word/PPT/Excel/txt/图片，按页计费）；文档带图表时勾「图文解析」。";
  } else {
    text = "当前 API 非 DeepSeek 官方接口：图片取决于模型是否支持视觉；文档只做本地文字提取（txt/md/docx/pptx/xlsx），PDF 请转成 Word/txt 或换 DeepSeek 官方 API。";
  }
  for (const id of ["#tutor-caps-msg", "#chat-caps-msg"]) {
    const el = $(id);
    if (el) el.textContent = text;
  }
}

const KEY_RECS = [
  {
    primary: true,
    name: "DeepSeek 官方（首选 · 功能最全）",
    base: "https://api.deepseek.com/v1",
    model: "deepseek-flash",
    keyUrl: "https://platform.deepseek.com/api_keys",
    note: "文本 + 识图 + 文档原生解析（Files API）+ OCR 全部支持；本作品默认验证过，价格低。",
  },
  {
    name: "通义千问 · 阿里云百炼",
    base: "https://dashscope.aliyuncs.com/compatible-mode/v1",
    model: "文本模型，或支持视觉的 qwen-vl 系列（见官网）",
    keyUrl: "https://bailian.console.aliyun.com/",
    note: "OpenAI 兼容；图片要选视觉模型；文档走本地取文。",
  },
  {
    name: "智谱 BigModel",
    base: "https://open.bigmodel.cn/api/paas/v4",
    model: "见官网（文本 / 视觉 glm-4v 系列）",
    keyUrl: "https://open.bigmodel.cn/",
    note: "OpenAI 兼容；图片要选视觉模型；文档走本地取文。",
  },
  {
    name: "Kimi · 月之暗面",
    base: "https://api.moonshot.cn/v1",
    model: "见官网（文本 / 支持视觉的型号）",
    keyUrl: "https://platform.moonshot.cn/",
    note: "OpenAI 兼容；图片要选视觉模型；文档走本地取文。",
  },
  {
    name: "硅基流动 SiliconFlow",
    base: "https://api.siliconflow.cn/v1",
    model: "见官网（开源文本 / 视觉模型）",
    keyUrl: "https://cloud.siliconflow.cn/",
    note: "OpenAI 兼容；开源模型多、价格低；图片要选视觉模型；文档走本地取文。",
  },
  {
    name: "OpenAI",
    base: "https://api.openai.com/v1",
    model: "见官网（gpt-4o 等支持视觉的型号）",
    keyUrl: "https://platform.openai.com/api-keys",
    note: "OpenAI 兼容；支持视觉；文档走本地取文（未适配 Files API）。",
  },
];

let keyRecsReady = false;

function renderKeyRecs() {
  const box = $("#key-recs");
  if (!box) return;
  box.innerHTML = `
    <button type="button" class="link pop-close" id="key-recs-close">关闭 ×</button>
    <p class="section-title" style="margin:0 0 2px">推荐接入的接口厂商</p>
    <p class="msg" style="margin:0 0 4px">这里的 Key 只存本机；换厂商还要改服务器 <code>.env</code>：<code>LLM_BASE_URL</code> / <code>LLM_MODEL</code>。</p>
    ${KEY_RECS.map((r) => `<div class="rec ${r.primary ? "primary" : ""}">
      <b>${esc(r.name)}</b>
      <div class="meta">Base URL：<code>${esc(r.base)}</code> · 模型：<code>${esc(r.model)}</code></div>
      <div class="meta">${esc(r.note)}</div>
      <div class="meta"><a href="${esc(r.keyUrl)}" target="_blank" rel="noopener">去申请 Key ↗</a></div>
    </div>`).join("")}
    <p class="msg" style="margin:6px 0 0">只有 DeepSeek 官方接口支持「文档原生解析 + OCR」；其他家：文字 / Office / PDF（装了 pypdf）本地取文，图片看模型是否支持视觉。价格与模型名以各家官网为准。</p>`;
  const closeBtn = box.querySelector("#key-recs-close");
  if (closeBtn) closeBtn.addEventListener("click", () => { box.hidden = true; });
}

function showKeyRecs(show) {
  const box = $("#key-recs");
  if (!box) return;
  if (show && !keyRecsReady) { renderKeyRecs(); keyRecsReady = true; }
  box.hidden = !show;
}

const LABELS = {
  goals: "目标", constraints: "硬约束", subjects: "科目", notes: "补充",
  level: "当前水平", basics: "已掌握", weekly_hours: "每周时间",
  style: "学习方式", weak: "卡点", deadline: "期望周期",
  pref_time: "高效时段", assess: "检验方式", stress: "压力",
  need_career: "职业建议", target: "目标院校",
};

const ROLE_META = {
  subject: { name: "学科教学", icon: "📐", cls: "subject" },
  career: { name: "职业规划", icon: "🧭", cls: "career" },
  psychology: { name: "心理支持", icon: "🌤", cls: "psychology" },
};

async function api(path, body) {
  const headers = {};
  if (body) headers["Content-Type"] = "application/json";
  const saved = localStorage.getItem("accessCode");
  if (saved) headers["X-Access-Code"] = saved;
  const userKey = localStorage.getItem("llmKey");
  if (userKey) headers["X-LLM-Key"] = userKey;
  const res = await fetch(path, body
    ? { method: "POST", headers, body: JSON.stringify(body) }
    : { headers });
  if (res.status === 401) {
    const entered = prompt("这个站点需要访问码");
    if (entered && entered.trim()) {
      localStorage.setItem("accessCode", entered.trim());
      return api(path, body);
    }
  }
  const data = await res.json();
  if (!res.ok) throw new Error(data.error || res.status);
  return data;
}

function renderStatus() {
  const el = $("#status");
  el.textContent = state.mock ? `mock 模式 · ${state.model}` : `已接模型 · ${state.model}`;
  el.className = "badge" + (state.mock ? "" : " live");
}

function renderQuiz() {
  const form = $("#quiz-form");
  form.innerHTML = "";
  for (const q of state.questions) {
    const wrap = document.createElement("div");
    wrap.className = "q";
    wrap.dataset.id = q.id;

    const title = document.createElement("p");
    title.className = "q-text";
    title.textContent = q.text;
    wrap.appendChild(title);

    if (!q.options || q.options.length === 0) {
      const input = document.createElement("input");
      input.name = q.id;
      input.placeholder = "选填";
      input.addEventListener("input", updateProgress);
      wrap.appendChild(input);
    } else {
      for (const opt of q.options) {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "opt";
        btn.textContent = opt;
        btn.addEventListener("click", () => {
          wrap.querySelectorAll(".opt").forEach((b) => b.classList.remove("active"));
          btn.classList.add("active");
          wrap.dataset.value = opt;
          updateVisibility();
          updateProgress();
        });
        wrap.appendChild(btn);
      }
    }
    form.appendChild(wrap);
  }
  updateVisibility();
  updateProgress();
}

function currentAnswers() {
  const answers = {};
  document.querySelectorAll(".q").forEach((wrap) => {
    if (!wrap.hidden && wrap.dataset.value) answers[wrap.dataset.id] = wrap.dataset.value;
  });
  document.querySelectorAll("input[name]").forEach((input) => {
    const wrap = input.closest(".q");
    if (!wrap.hidden && input.value.trim()) answers[input.name] = input.value.trim();
  });
  return answers;
}

function updateVisibility() {
  const answers = currentAnswers();
  document.querySelectorAll(".q").forEach((wrap) => {
    const q = state.questions.find((item) => item.id === wrap.dataset.id);
    if (!q || !q.skip_if) return;
    const hidden = Object.entries(q.skip_if).some(([key, values]) => values.includes(answers[key]));
    wrap.hidden = hidden;
    if (hidden) delete wrap.dataset.value;
  });
}

function updateProgress() {
  const visible = [...document.querySelectorAll(".q")].filter((w) => !w.hidden);
  const done = visible.filter((w) => {
    if (w.dataset.value) return true;
    const input = w.querySelector("input");
    return input && input.value.trim();
  }).length;
  const pct = visible.length ? Math.round((done / visible.length) * 100) : 0;
  $("#progress-bar").style.width = pct + "%";
  $("#progress-text").textContent = `${done} / ${visible.length}`;
}

function renderProfile() {
  const box = $("#profile-box");
  if (!state.profile) {
    box.className = "card empty";
    box.textContent = "还没有画像，先去做问卷。";
    return;
  }
  box.className = "card";
  const entries = Object.entries(state.profile)
    .filter(([, v]) => (Array.isArray(v) ? v.length : v));
  box.innerHTML = '<dl class="kv">' + entries.map(([k, v]) =>
    `<dt>${LABELS[k] || k}</dt><dd>${Array.isArray(v) ? v.join("、") : v}</dd>`
  ).join("") + "</dl>";
}

function renderPlan() {
  const box = $("#plan-box");
  const meta = $("#plan-meta");
  box.className = "card";
  if (!state.plan || !state.plan.text) {
    box.textContent = "还没有计划，点上面的按钮生成。";
    meta.textContent = "";
    return;
  }
  meta.textContent = `第 ${state.plan.version} 版 · ${state.plan.updated || ""} · ${state.plan.reason || ""}`;
  box.classList.add("md");
  box.innerHTML = mdToHtml(state.plan.text);
}

function inline(s) {
  return s
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`]+)`/g, "<code>$1</code>");
}

function mdToHtml(src) {
  const escaped = String(src)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
  const html = [];
  let inList = false;
  let inCode = false;
  let code = [];
  const closeList = () => {
    if (inList) {
      html.push("</ul>");
      inList = false;
    }
  };
  for (const raw of escaped.split(/\r?\n/)) {
    const text = raw.trim();
    if (text.startsWith("```")) {
      if (inCode) {
        html.push("<pre><code>" + code.join("\n") + "</code></pre>");
        code = [];
        inCode = false;
      } else {
        closeList();
        inCode = true;
      }
      continue;
    }
    if (inCode) {
      code.push(raw);
      continue;
    }
    if (!text) {
      closeList();
      continue;
    }
    const heading = text.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      closeList();
      const level = Math.min(4, heading[1].length + 1);
      html.push(`<h${level}>${inline(heading[2])}</h${level}>`);
      continue;
    }
    const item = text.match(/^(?:[-*]|\d+\.)\s+(.*)$/);
    if (item) {
      if (!inList) {
        html.push("<ul>");
        inList = true;
      }
      html.push(`<li>${inline(item[1])}</li>`);
      continue;
    }
    closeList();
    html.push(`<p>${inline(text)}</p>`);
  }
  closeList();
  if (inCode) html.push("<pre><code>" + code.join("\n") + "</code></pre>");
  return html.join("");
}

function renderMastery(list) {
  const box = $("#mastery");
  if (!list || !list.length) {
    box.innerHTML = "";
    return;
  }
  const rows = list.map((item) => `
    <div class="mrow">
      <span class="msub">${item.subject}</span>
      <span class="mbar"><span style="width:${item.score}%"></span></span>
      <span class="mval">${item.score}</span>
    </div>`).join("");
  box.innerHTML = '<p class="section-title">近 14 天掌握度</p>' + rows
    + '<p class="hint">按打卡时长与自评估算，只用于调整计划，不是成绩。</p>';
}

/* ---------- F2 掌握度雷达图（纯 SVG，数据来自 mastery[].score） ---------- */
function renderRadar(list) {
  const box = $("#radar");
  if (!box) return;
  const items = (list || []).slice(0, 4);
  if (!items.length) { box.innerHTML = ""; return; }
  const C = 160, R = 104;
  const angles = [-90, 0, 90, 180].map((d) => (d * Math.PI) / 180);
  const at = (i, frac) => [
    C + R * frac * Math.cos(angles[i]),
    C + R * frac * Math.sin(angles[i]),
  ];
  const poly = (pts) => pts.map(([x, y]) => `${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const ring = (frac) => poly(angles.map((_, i) => at(i, frac)));
  const grid = [0.25, 0.5, 0.75, 1]
    .map((f) => `<polygon class="radar-grid" points="${ring(f)}"/>`).join("");
  const axes = angles.map((_, i) => {
    const [x, y] = at(i, 1);
    return `<line class="radar-axis" x1="${C}" y1="${C}" x2="${x.toFixed(1)}" y2="${y.toFixed(1)}"/>`;
  }).join("");
  const scores = items.map((it) => Math.max(0, Math.min(100, Number(it.score) || 0)));
  const shape = poly(items.map((_, i) => at(i, scores[i] / 100)));
  const dots = items.map((_, i) => {
    const [x, y] = at(i, scores[i] / 100);
    return `<circle class="radar-dot" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="3"/>`;
  }).join("");
  const labels = items.map((it, i) => {
    const [x, y] = at(i, 1);
    const anchor = i === 0 || i === 2 ? "middle" : i === 1 ? "start" : "end";
    const lx = i === 1 ? x + 8 : i === 3 ? x - 8 : x;
    const ly = i === 0 ? y - 24 : i === 2 ? y + 18 : y + 2;
    return `<text class="radar-label" x="${lx.toFixed(1)}" y="${ly.toFixed(1)}" text-anchor="${anchor}">${esc(it.subject)}</text>`
      + `<text class="radar-score" x="${lx.toFixed(1)}" y="${(ly + 15).toFixed(1)}" text-anchor="${anchor}">${scores[i]}</text>`;
  }).join("");
  box.innerHTML = '<p class="section-title">掌握度雷达 · 满分 100</p>'
    + `<svg class="radar-svg" viewBox="0 0 320 320" role="img" aria-label="四科掌握度雷达图">`
    + grid + axes
    + `<polygon class="radar-shape" points="${shape}"/>`
    + dots + labels
    + "</svg>";
}

/* ---------- F3 学习路径时间线（以 plan.started 为第 1 周起点，4 阶段 × 7 天） ---------- */
let checkinEntries = [];
let timelineSelected = -1;
let timelinePlanKey = "";

function parseDay(value) {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(value || ""));
  if (!m) return null;
  return new Date(Number(m[1]), Number(m[2]) - 1, Number(m[3]));
}

function shortDay(d) {
  return `${String(d.getMonth() + 1).padStart(2, "0")}/${String(d.getDate()).padStart(2, "0")}`;
}

function extractCheckins(groups) {
  const out = [];
  for (const g of groups || []) {
    for (const e of g.entries || []) {
      if (e.source === "review") out.push(e);
    }
  }
  return out;
}

function renderTimeline(plan, checkins) {
  const box = $("#timeline");
  if (!box) return;
  const startDay = (plan && (plan.started || plan.updated)) || "";
  const start = parseDay(startDay);
  if (!start) {
    box.innerHTML = '<p class="timeline-empty">先生成计划</p>';
    timelineSelected = -1;
    timelinePlanKey = "";
    return;
  }
  const key = `${startDay}|${plan.version || ""}`;
  if (key !== timelinePlanKey) { timelinePlanKey = key; timelineSelected = -1; }

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  const stages = [];
  for (let i = 0; i < 4; i++) {
    const s = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i * 7);
    const e = new Date(start.getFullYear(), start.getMonth(), start.getDate() + (i + 1) * 7);
    const status = today >= e ? "done" : today >= s ? "current" : "upcoming";
    const entries = (checkins || []).filter((c) => {
      const d = parseDay(c.date);
      return d && d >= s && d < e;
    });
    const minutes = entries.reduce((sum, c) => {
      const m = /(\d+)\s*分钟/.exec(c.text || "");
      return sum + (m ? Number(m[1]) : 0);
    }, 0);
    stages.push({ i, s, e, status, entries, minutes });
  }
  if (timelineSelected < 0 || timelineSelected > 3) {
    const cur = stages.findIndex((st) => st.status === "current");
    timelineSelected = cur >= 0 ? cur : (today < stages[0].s ? 0 : 3);
  }

  const statusText = { done: "已完成", current: "进行中", upcoming: "未开始" };
  const nodes = stages.map((st) => `
    <button type="button" class="tl-node ${st.status}${st.i === timelineSelected ? " selected" : ""}" data-index="${st.i}" aria-pressed="${st.i === timelineSelected}">
      <span class="tl-dot"></span>
      <span class="tl-label">第 ${st.i + 1} 阶段<span class="tl-status">${statusText[st.status]}</span></span>
      <span class="tl-range">${shortDay(st.s)} – ${shortDay(new Date(st.e.getTime() - 86400000))}</span>
      <span class="tl-stat">${st.entries.length} 次 · ${st.minutes} 分钟</span>
    </button>`).join("");

  const sel = stages[timelineSelected];
  const list = sel.entries.length
    ? `<ul class="slices">${sel.entries.map((en) => `<li><span class="idx">#${en.id}</span><span>${esc(en.date)} · ${esc(en.text)}</span></li>`).join("")}</ul>`
    : '<p class="timeline-none">这段时间没有打卡</p>';

  box.innerHTML = '<p class="section-title">学习路径 · 四阶段时间线</p>'
    + `<p class="timeline-meta">起点 ${esc(startDay)} · 每阶段 7 天</p>`
    + `<div class="timeline-track">${nodes}</div>`
    + `<div class="tl-detail"><p class="tl-detail-title">第 ${timelineSelected + 1} 阶段打卡（${sel.entries.length} 条）</p>${list}</div>`;

  box.querySelectorAll(".tl-node").forEach((btn) => {
    btn.addEventListener("click", () => {
      timelineSelected = Number(btn.dataset.index);
      renderTimeline(plan, checkins);
    });
  });
}

function roleMeta(role, data) {
  if (ROLE_META[role]) return ROLE_META[role];
  const names = (data && (data.role_names || (data.brief && data.brief.role_names))) || {};
  return { name: names[role] || role, icon: "✦", cls: "subject" };
}

function renderChat(data) {
  const root = $("#chat-result");
  root.innerHTML = "";

  if (data.brief && data.brief.summary) {
    const card = document.createElement("div");
    card.className = "card brief";
    const title = document.createElement("p");
    title.className = "section-title";
    title.textContent = "主导师简报" + (data.brief.source === "model" ? " · 模型生成" : " · 规则回退");
    const text = document.createElement("p");
    text.textContent = data.brief.summary;
    card.append(title, text);
    root.appendChild(card);
  }

  if (data.classification) {
    const line = document.createElement("p");
    line.className = "msg";
    const hot = Object.entries(data.classification.hot || {}).map(([tag, count]) => `${tag}×${count}`).join("、");
    line.textContent = `归类：${data.classification.name} · ${(data.classification.tags || []).join("、") || "无标签"}`
      + `（${data.classification.source === "model" ? "模型判断" : "规则匹配"}${hot ? " · 近期热度 " + hot : ""}）`;
    root.appendChild(line);
  }

  const chips = document.createElement("div");
  chips.className = "chips";
  data.roles.forEach((role, i) => {
    const meta = roleMeta(role, data);
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = `0${i + 1} · ${meta.name}`;
    chips.appendChild(chip);
  });
  root.appendChild(chips);

  Object.entries(data.answers).forEach(([role, text], i) => {
    const meta = roleMeta(role, data);
    const block = document.createElement("div");
    block.className = "role-block " + meta.cls;

    const head = document.createElement("div");
    head.className = "role-head";
    head.innerHTML = `<span class="role-icon">${meta.icon}</span><h3>${esc(meta.name)}</h3><span class="role-idx">0${i + 1}</span>`;
    block.appendChild(head);
    const task = data.brief && data.brief.tasks ? data.brief.tasks[role] : "";
    if (task) {
      const taskLine = document.createElement("p");
      taskLine.className = "role-task";
      taskLine.textContent = "任务：" + task;
      block.appendChild(taskLine);
    }
    const body = document.createElement("div");
    body.className = "md";
    body.innerHTML = mdToHtml(text);
    block.appendChild(body);
    root.appendChild(block);
  });

  if (data.context.length) {
    const list = document.createElement("ul");
    list.className = "slices";
    data.context.forEach((e, i) => {
      const li = document.createElement("li");
      li.innerHTML = `<span class="idx">0${i + 1}</span><span></span>`;
      const hit = e.matched && e.matched.length ? ` · 命中 ${e.matched.join("、")}` : "";
      li.lastChild.textContent = `#${e.id} ${e.text}${hit}`;
      list.appendChild(li);
    });
    root.appendChild(list);
  }

  if (data.entry) {
    const entry = document.createElement("p");
    entry.className = "entry";
    const tierName = data.salience ? (data.salience.tier === "core" ? "核心" : "次要") : "";
    entry.textContent = `已回写一条经历 #${data.entry.id}${tierName ? ` · ${tierName}层` : ""}`;
    root.appendChild(entry);
  } else if (data.salience) {
    const skipped = document.createElement("p");
    skipped.className = "entry";
    skipped.textContent = `本次信息未入库（${data.salience.reason}）`;
    root.appendChild(skipped);
  }

  const att = data.attachments || {};
  if ((att.images && att.images.length) || (att.files && att.files.length)) {
    const bits = [];
    if (att.images && att.images.length) bits.push("图片 " + att.images.map(esc).join("、"));
    if (att.files && att.files.length) bits.push("文档 " + att.files.map(esc).join("、"));
    const line = document.createElement("p");
    line.className = "entry";
    line.textContent = "随附材料：" + bits.join("；");
    root.appendChild(line);
  }

  if (data.usage) {
    const usage = document.createElement("p");
    usage.className = "entry";
    const cacheHit = data.usage.cache_hit_tokens || 0;
    usage.textContent = `本次 ${data.usage.calls} 次调用 · 输入 ${data.usage.prompt_tokens} / 输出 ${data.usage.completion_tokens} tokens`
      + (cacheHit ? ` · 缓存命中 ${cacheHit} tokens` : "");
    root.appendChild(usage);
    if (data.cached) {
      const cachedLine = document.createElement("p");
      cachedLine.className = "entry";
      cachedLine.textContent = "命中缓存：同一问题 + 同一同意状态，未调用模型、未重复入库";
      root.appendChild(cachedLine);
    }
  }
}

function switchTab(name) {
  document.querySelectorAll(".steps button").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === name);
  });
  document.querySelectorAll("main .panel").forEach((sec) => {
    sec.hidden = sec.id !== `tab-${name}`;
  });
  history.replaceState(null, "", "#" + name);
}

document.querySelectorAll(".steps button[data-tab]").forEach((btn) => {
  btn.addEventListener("click", () => {
    switchTab(btn.dataset.tab);
    if (btn.dataset.tab === "memory") loadMemory();
    if (btn.dataset.tab === "tutors") loadTutors();
  });
});

const moreTabs = $("#more-tabs");
const moreMenu = $("#more-menu");
if (moreTabs && moreMenu) {
  moreTabs.addEventListener("click", (e) => {
    e.stopPropagation();
    moreMenu.hidden = !moreMenu.hidden;
  });
  moreMenu.querySelectorAll("button").forEach((btn) => btn.addEventListener("click", () => { moreMenu.hidden = true; }));
  document.addEventListener("click", () => { if (!moreMenu.hidden) moreMenu.hidden = true; });
}

async function loadMemory() {
  const box = $("#memory-box");
  try {
    const data = await api("/api/memory");
    checkinEntries = extractCheckins(data.groups);
    renderTimeline(state.plan, checkinEntries);
    box.innerHTML = "";
    if (!data.groups.length) {
      box.textContent = "还没有记忆条目。";
      return;
    }
    const hot = Object.entries(data.hot || {}).sort((a, b) => b[1] - a[1]).slice(0, 10);
    if (hot.length) {
      const hotBox = document.createElement("section");
      hotBox.className = "mgroup";
      const hotTitle = document.createElement("h3");
      hotTitle.textContent = "近 10 次提问热点";
      hotBox.appendChild(hotTitle);
      const hotChips = document.createElement("div");
      hotChips.className = "chips";
      for (const [tag, count] of hot) {
        const chip = document.createElement("span");
        chip.className = "chip";
        chip.textContent = `${tag} ${count}`;
        hotChips.appendChild(chip);
      }
      hotBox.appendChild(hotChips);
      box.appendChild(hotBox);
    }
    for (const group of data.groups) {
      if (!group.count) continue;
      const section = document.createElement("section");
      section.className = "mgroup";

      const title = document.createElement("h3");
      title.textContent = group.name;
      const count = document.createElement("span");
      count.className = "mcount";
      count.textContent = group.count;
      title.appendChild(count);
      section.appendChild(title);

      if (group.desc) {
        const desc = document.createElement("p");
        desc.className = "hint";
        desc.textContent = group.desc;
        section.appendChild(desc);
      }

      const chips = document.createElement("div");
      chips.className = "chips";
      for (const tag of group.tags.slice(0, 10)) {
        const chip = document.createElement("span");
        chip.className = "chip";
        chip.textContent = `${tag.tag} ${tag.count}`;
        chips.appendChild(chip);
      }
      section.appendChild(chips);

      const list = document.createElement("ul");
      list.className = "slices";
      for (const entry of group.entries.slice(0, 5)) {
        const li = document.createElement("li");
        const idx = document.createElement("span");
        idx.className = "idx";
        idx.textContent = `#${entry.id}`;
        const text = document.createElement("span");
        text.textContent = entry.text;
        li.append(idx, text);
        if (entry.tier === "minor") {
          const badge = document.createElement("span");
          badge.className = "tier";
          badge.textContent = "次要";
          li.appendChild(badge);
        }
        const actions = document.createElement("span");
        actions.className = "row-actions";
        const edit = document.createElement("button");
        edit.className = "link";
        edit.textContent = "编辑";
        edit.addEventListener("click", async () => {
          const input = prompt("标签，用逗号分隔", (entry.tags || []).join(","));
          if (input === null) return;
          await api("/api/privacy/update", {
            id: entry.id,
            tags: input.split(/[,，]/).map((s) => s.trim()).filter(Boolean),
          });
          loadMemory();
        });
        const remove = document.createElement("button");
        remove.className = "link danger";
        remove.textContent = "删除";
        remove.addEventListener("click", async () => {
          if (!(await askConfirm(`删除 #${entry.id}？`))) return;
          await api("/api/privacy/delete", { id: entry.id });
          loadMemory();
        });
        actions.append(edit, remove);
        li.appendChild(actions);
        list.appendChild(li);
      }
      section.appendChild(list);
      box.appendChild(section);
    }
  } catch (err) {
    box.textContent = "加载失败：" + err.message;
  }
}

$("#submit-quiz").addEventListener("click", async () => {
  const msg = $("#quiz-msg");
  try {
    msg.className = "msg";
    msg.textContent = "提交中…";
    const data = await api("/api/profile", { answers: currentAnswers() });
    state.profile = data.profile;
    renderProfile();
    msg.textContent = "画像已生成";
    switchTab("profile");
  } catch (err) {
    msg.textContent = err.message;
    msg.className = "msg error";
  }
});

$("#gen-plan").addEventListener("click", async () => {
  const box = $("#plan-box");
  const button = $("#gen-plan");
  try {
    button.disabled = true;
    button.textContent = "生成中…";
    box.className = "card";
    box.textContent = "生成中…";
    const data = await api("/api/plan", {});
    state.plan = data.plan;
    renderPlan();
    renderTimeline(state.plan, checkinEntries);
  } catch (err) {
    box.textContent = err.message;
  } finally {
    button.disabled = false;
    button.textContent = "生成学习计划";
  }
});

async function askStream(question, consent, extra) {
  const root = $("#chat-result");
  const data = { roles: [], answers: {}, context: [], brief: null, classification: null };
  root.innerHTML = '<p class="hint">连接中…</p>';
  const headers = { "Content-Type": "application/json" };
  const saved = localStorage.getItem("accessCode");
  if (saved) headers["X-Access-Code"] = saved;
  const userKey = localStorage.getItem("llmKey");
  if (userKey) headers["X-LLM-Key"] = userKey;
  const res = await fetch("/api/ask_stream", {
    method: "POST",
    headers,
    body: JSON.stringify({ question, consent_sensitive: consent, ...(extra || {}) }),
  });
  if (!res.ok || !res.body) throw new Error("流式接口不可用");

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let index;
    while ((index = buffer.indexOf("\n\n")) >= 0) {
      const chunk = buffer.slice(0, index);
      buffer = buffer.slice(index + 2);
      const line = chunk.split("\n").find((l) => l.startsWith("data:"));
      if (!line) continue;
      let event;
      try {
        event = JSON.parse(line.slice(5).trim());
      } catch {
        continue;
      }
      if (event.type === "stage") {
        root.innerHTML = `<p class="hint">${event.text}…</p>`;
      } else if (event.type === "brief") {
        data.brief = event;
        renderChat(data);
      } else if (event.type === "role_delta") {
        if (!data.roles.includes(event.role)) data.roles.push(event.role);
        data.answers[event.role] = (data.answers[event.role] || "") + event.text;
        renderChat(data);
      } else if (event.type === "role") {
        if (!data.roles.includes(event.role)) data.roles.push(event.role);
        data.answers[event.role] = event.text;
        renderChat(data);
      } else if (event.type === "role_error") {
        data.answers[event.role] = `（该角色失败：${event.message}）`;
        if (!data.roles.includes(event.role)) data.roles.push(event.role);
        renderChat(data);
      } else if (event.type === "done") {
        Object.assign(data, event);
        renderChat(data);
      } else if (event.type === "error") {
        throw new Error(event.message);
      }
    }
  }
}

$("#ask").addEventListener("click", async () => {
  const question = $("#question").value.trim();
  if (!question) return;
  const consent = $("#consent").checked;
  const button = $("#ask");
  const attPayload = { images: [], files: [], rich_layout: $("#chat-rich").checked };
  try {
    button.disabled = true;
    button.textContent = "回答中…";
    for (const f of state.chatImages) attPayload.images.push({ name: f.name, data: await fileToBase64(f) });
    for (const f of state.chatFiles) attPayload.files.push({ name: f.name, data: await fileToBase64(f) });
    await askStream(question, consent, attPayload);
    state.chatImages = [];
    state.chatFiles = [];
    renderChatAttachments();
  } catch (err) {
    try {
      renderChat(await api("/api/ask", { question, consent_sensitive: consent, ...attPayload }));
    } catch (fallbackErr) {
      $("#chat-result").innerHTML = `<p class="msg error">${esc(fallbackErr.message)}</p>`;
    }
  } finally {
    button.disabled = false;
    button.textContent = "提问";
  }
});

$("#chat-images").addEventListener("change", (e) => {
  const files = Array.from(e.target.files || []);
  e.target.value = "";
  for (const f of files) {
    if (state.chatImages.length >= 4) { toast("最多附带 4 张图片", "error"); break; }
    if (f.size > 8 * 1024 * 1024) { toast(`《${f.name}》超过 8MB，换小一点的图片`, "error"); continue; }
    state.chatImages.push(f);
  }
  renderChatAttachments();
});

$("#chat-files").addEventListener("change", (e) => {
  const files = Array.from(e.target.files || []);
  e.target.value = "";
  for (const f of files) {
    if (state.chatFiles.length >= 3) { toast("最多附带 3 个文档", "error"); break; }
    if (f.size > 20 * 1024 * 1024) { toast(`《${f.name}》超过 20MB，换小一点的文档`, "error"); continue; }
    state.chatFiles.push(f);
  }
  renderChatAttachments();
});

$("#clear-profile").addEventListener("click", async () => {
  if (!(await askConfirm("删除画像？删除后可以重新做问卷，记忆条目不受影响。"))) return;
  await fetch("/api/profile", { method: "DELETE" });
  state.profile = null;
  renderProfile();
});

$("#refresh-memory").addEventListener("click", loadMemory);

function fmtValue(value) {
  if (Array.isArray(value)) return value.length ? value.join("、") : "（空）";
  return value === undefined || value === null || value === "" ? "（空）" : value;
}

$("#save-note").addEventListener("click", async () => {
  const text = $("#note-text").value.trim();
  const msg = $("#note-msg");
  if (!text) {
    msg.textContent = "先写点什么";
    msg.className = "msg error";
    return;
  }
  const button = $("#save-note");
  try {
    button.disabled = true;
    button.textContent = "保存并更新中…";
    msg.textContent = "";
    msg.className = "msg";
    const data = await api("/api/note", {
      text,
      sensitivity: $("#note-sensitivity").value,
      replan: $("#note-replan").checked,
    });
    if (data.skipped) {
      $("#note-result").innerHTML =
        `<p class="msg">这条信息太短或属于寒暄，没有入库（${data.salience.reason}）。</p>`;
      return;
    }
    let html = `<p class="entry">已写入记忆 #${data.entry.id} · ${data.entry.tier === "core" ? "核心层" : "次要层"}</p>`;
    if (data.classification) {
      const tags = (data.classification.tags || []).join("、") || "无标签";
      html += `<p class="msg">归类：${data.classification.name} · ${tags}</p>`;
    }
    const changes = data.profile_changes || [];
    if (changes.length) {
      html += '<p class="section-title">画像更新</p><ul class="slices">' +
        changes.map((ch) =>
          `<li><span class="idx">${LABELS[ch.field] || ch.field}</span><span>${fmtValue(ch.before)} → ${fmtValue(ch.after)}</span></li>`
        ).join("") + "</ul>";
    } else {
      html += `<p class="entry">画像没有变化：${data.profile_reason || "没有可更新的字段"}</p>`;
    }
    if (data.replanned && data.plan) {
      html += `<p class="entry">计划已更新为第 ${data.plan.version} 版 · ${data.plan.reason}</p>`;
    } else if (data.plan && data.plan.error) {
      html += `<p class="msg error">计划重排失败：${data.plan.error}</p>`;
    }
    if (state.mock) {
      html += '<p class="msg">当前是 mock 模式：画像更新与重排由本地规则模拟。</p>';
    }
    $("#note-result").innerHTML = html;
    if (data.profile) {
      state.profile = data.profile;
      renderProfile();
    }
    if (data.plan && data.plan.text) {
      state.plan = data.plan;
      renderPlan();
    }
    $("#note-text").value = "";
    loadMemory();
  } catch (err) {
    msg.textContent = err.message;
    msg.className = "msg error";
  } finally {
    button.disabled = false;
    button.textContent = "保存并更新画像";
  }
});

$("#user-key").addEventListener("input", (event) => {
  const value = event.target.value.trim();
  if (value) localStorage.setItem("llmKey", value);
  else localStorage.removeItem("llmKey");
});

$("#user-key").addEventListener("focus", () => showKeyRecs(true));
$("#key-recs-btn").addEventListener("click", (e) => {
  e.stopPropagation();
  showKeyRecs($("#key-recs").hidden);
});
document.addEventListener("click", (e) => {
  const box = $("#key-recs");
  if (!box || box.hidden) return;
  if (e.target && e.target.closest && e.target.closest(".key-row")) return;
  box.hidden = true;
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { const box = $("#key-recs"); if (box) box.hidden = true; }
});

$("#check").addEventListener("click", async () => {
  const button = $("#check");
  const subject = $("#subject").value;
  const minutes = $("#minutes").value;
  const note = $("#note").value.trim();
  try {
    button.disabled = true;
    button.textContent = "记录并重排中…";
    const data = await api("/api/checkin", { subject, minutes, rating: state.rating, note });
    let html = `<p class="entry">已记录 #${data.entry.id}：${data.entry.text}</p>`;
    if (data.classification) {
      const hot = Object.entries(data.classification.hot || {}).map(([t, c]) => `${t}×${c}`).join("、");
      html += `<p class="msg">归类：${data.classification.name} · ${(data.classification.tags || []).join("、") || "无标签"}${hot ? "（近期热度 " + hot + "）" : ""}</p>`;
    }
    if (data.replanned && data.plan) {
      state.plan = data.plan;
      renderPlan();
      html += `<p class="entry">计划已更新为第 ${data.plan.version} 版 · ${data.plan.reason}</p>`;
    }
    if (data.plan_error) {
      html += `<p class="msg error">计划重排失败：${data.plan_error}（打卡已保存）</p>`;
    }
    $("#checkin-result").innerHTML = html;
    renderMastery(data.mastery);
    renderRadar(data.mastery);
    loadMemory();
  } catch (err) {
    $("#checkin-result").innerHTML = `<p class="msg error">${err.message}</p>`;
  } finally {
    button.disabled = false;
    button.textContent = "打卡并重排计划";
  }
});

document.querySelectorAll("#ratings .opt").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("#ratings .opt").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.rating = btn.dataset.rating;
  });
});

/* ---------- 自定义导师：skill 人格 + 关键词记忆 ---------- */
async function loadTutors() {
  try {
    const data = await api("/api/tutors");
    state.tutors = data.tutors || [];
    state.tutorSkills = data.skills || [];
    state.roleMemory = data.roles || [];
    state.personas = data.personas || [];
    const sel = $("#tutor-skill");
    if (sel && !sel.options.length) {
      sel.innerHTML = state.tutorSkills.map((s) => `<option value="${esc(s.id)}">${esc(s.name)}</option>`).join("");
    }
    const psel = $("#tutor-persona");
    if (psel && !psel.options.length) {
      psel.innerHTML = state.personas.map((p) => `<option value="${esc(p.id)}">${esc(p.name)}</option>`).join("");
    }
    if (state.activeTutor && !state.tutors.some((t) => t.id === state.activeTutor)) state.activeTutor = null;
    renderTutors();
  } catch (err) {
    const box = $("#tutor-list");
    if (box) box.textContent = "加载失败：" + err.message;
  }
}

function renderTutors() {
  const box = $("#tutor-list");
  if (!box) return;
  const cards = state.tutors.map((t) => {
    const kws = t.keywords.slice(0, 10).map((k) => `<span class="chip">${esc(k.word)} ×${k.count}</span>`).join("")
      || '<span class="hint">还没有关键词</span>';
    const methods = t.methods.slice(0, 6).map((k) => `<span class="chip">${esc(k.word)} ×${k.count}</span>`).join("");
    return `<div class="tutor-card${state.activeTutor === t.id ? " active" : ""}">
      <h3>${esc(t.name)}</h3>
      <p class="meta">${esc(t.domain)} · skill: ${esc(t.skill)} · 性格：${esc(t.persona_name || "默认")} · 已聊 ${t.count} 次</p>
      <select class="tutor-persona-select" data-id="${esc(t.id)}" aria-label="切换性格">${(state.personas || []).map((p) => `<option value="${esc(p.id)}"${p.id === (t.persona || "default") ? " selected" : ""}>性格：${esc(p.name)}</option>`).join("")}</select>
      <p class="meta">问题关键词</p><div class="chips">${kws}</div>
      ${methods ? `<p class="meta">用过的方法</p><div class="chips">${methods}</div>` : ""}
      <div class="actions">
        <button class="ghost tutor-pick" data-id="${esc(t.id)}">向 TA 提问</button>
        <button class="ghost tutor-del" data-id="${esc(t.id)}">删除</button>
      </div>
    </div>`;
  }).join("");
  const builtin = (state.roleMemory || []).filter((r) => r.count > 0);
  const extra = builtin.length
    ? '<div class="tutor-card"><h3>内置下级导师记住的关键词</h3>' + builtin.map((r) =>
        `<p class="meta">${esc(r.name)} · 已带 ${r.count} 题</p><div class="chips">` +
        r.keywords.slice(0, 8).map((k) => `<span class="chip">${esc(k.word)} ×${k.count}</span>`).join("") + "</div>" +
        (r.methods.length ? '<p class="meta">用过的方法</p><div class="chips">' + r.methods.slice(0, 6).map((k) => `<span class="chip">${esc(k.word)} ×${k.count}</span>`).join("") + "</div>" : "")
      ).join("") + "</div>"
    : "";
  box.innerHTML = (cards || '<p class="hint">还没有自定义导师。在下面新建一个，选一份 skill 就行。</p>') + extra;
  box.querySelectorAll(".tutor-pick").forEach((btn) => btn.addEventListener("click", () => {
    state.activeTutor = btn.dataset.id;
    renderTutors();
    const cur = state.tutors.find((t) => t.id === state.activeTutor);
    const msg = $("#tutor-ask-msg");
    if (msg && cur) { msg.className = "msg"; msg.textContent = `当前导师：${cur.name}（${cur.domain}）`; }
    if ($("#tutor-question")) $("#tutor-question").focus();
  }));
  box.querySelectorAll(".tutor-del").forEach((btn) => btn.addEventListener("click", async () => {
    if (!(await askConfirm("删除这个导师和它的关键词记忆？"))) return;
    try {
      await api("/api/tutors/delete", { id: btn.dataset.id });
      if (state.activeTutor === btn.dataset.id) state.activeTutor = null;
      loadTutors();
    } catch (err) { toast(err.message, "error"); }
  }));
  box.querySelectorAll(".tutor-persona-select").forEach((selEl) => selEl.addEventListener("change", async () => {
    try {
      const data = await api("/api/tutors/update", { id: selEl.dataset.id, persona: selEl.value });
      state.tutors = state.tutors.map((t) => (t.id === data.tutor.id ? data.tutor : t));
      renderTutors();
      const msg = $("#tutor-ask-msg");
      if (msg) { msg.className = "msg"; msg.textContent = `「${data.tutor.name}」的性格已改为：${data.tutor.persona_name}`; }
    } catch (err) { toast(err.message, "error"); loadTutors(); }
  }));
}

$("#create-tutor").addEventListener("click", async () => {
  const msg = $("#tutor-msg");
  const button = $("#create-tutor");
  try {
    button.disabled = true;
    msg.className = "msg";
    msg.textContent = "创建中…";
    const data = await api("/api/tutors", {
      name: $("#tutor-name").value.trim(),
      domain: $("#tutor-domain").value.trim(),
      skill: $("#tutor-skill").value,
      prompt: $("#tutor-prompt").value.trim(),
      persona: $("#tutor-persona").value,
    });
    msg.textContent = `已创建导师「${data.tutor.name}」，点卡片上的「向 TA 提问」开始。`;
    $("#tutor-name").value = "";
    $("#tutor-domain").value = "";
    $("#tutor-prompt").value = "";
    state.activeTutor = data.tutor.id;
    await loadTutors();
  } catch (err) {
    msg.className = "msg error";
    msg.textContent = err.message;
  } finally {
    button.disabled = false;
  }
});

$("#fetch-skill").addEventListener("click", async () => {
  const msg = $("#tutor-msg");
  const url = $("#tutor-skill-url").value.trim();
  if (!url) {
    msg.className = "msg error";
    msg.textContent = "先粘贴一个 skill 的网址（http/https）";
    return;
  }
  try {
    msg.className = "msg";
    msg.textContent = "抓取中…";
    const data = await api("/api/skills/fetch", { url });
    $("#tutor-prompt").value = data.skill.text;
    $("#tutor-skill").value = "custom";
    msg.textContent = `已抓取 ${data.skill.chars} 字，填到上面的 skill 框里了；确认无误再点「创建导师」（请只导入你有权使用的公开 skill）`;
  } catch (err) {
    msg.className = "msg error";
    msg.textContent = err.message;
  }
});

function renderTutorResult(data) {
  let html = `<div class="card brief"><p class="section-title">${esc(data.tutor.name)} 的回答</p><div class="md">${mdToHtml(data.answer)}</div></div>`;
  html += `<p class="msg">这次记住的关键词：问题 ${data.keywords.map(esc).join("、") || "无"}${data.methods.length ? "；方法 " + data.methods.map(esc).join("、") : ""}</p>`;
  const att = data.attachments || {};
  if ((att.images && att.images.length) || (att.files && att.files.length)) {
    const bits = [];
    if (att.images && att.images.length) bits.push("图片 " + att.images.map(esc).join("、"));
    if (att.files && att.files.length) bits.push("文档 " + att.files.map(esc).join("、"));
    html += `<p class="msg">随附材料：${bits.join("；")}</p>`;
  }
  html += `<p class="section-title">${esc(data.tutor.name)} 现在记住的</p><div class="chips">` +
    data.tutor.keywords.slice(0, 14).map((k) => `<span class="chip">${esc(k.word)} ×${k.count}</span>`).join("") + "</div>";
  if (data.tutor.methods.length) {
    html += '<div class="chips">' + data.tutor.methods.slice(0, 8).map((k) => `<span class="chip">方法 · ${esc(k.word)} ×${k.count}</span>`).join("") + "</div>";
  }
  $("#tutor-result").innerHTML = html;
  state.tutors = state.tutors.map((t) => (t.id === data.tutor.id ? data.tutor : t));
  renderTutors();
}

async function tutorAskStream(tutorId, question, onDelta, extra) {
  const headers = { "Content-Type": "application/json" };
  const saved = localStorage.getItem("accessCode");
  if (saved) headers["X-Access-Code"] = saved;
  const userKey = localStorage.getItem("llmKey");
  if (userKey) headers["X-LLM-Key"] = userKey;
  const res = await fetch("/api/tutor_ask_stream", {
    method: "POST", headers, body: JSON.stringify({ id: tutorId, question, ...(extra || {}) }),
  });
  if (!res.ok || !res.body) throw new Error("流式接口不可用");
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let full = "";
  let result = null;
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split("\n\n");
    buffer = parts.pop();
    for (const chunk of parts) {
      const line = chunk.split("\n").find((l) => l.startsWith("data:"));
      if (!line) continue;
      let event;
      try { event = JSON.parse(line.slice(5).trim()); } catch (err) { continue; }
      if (event.type === "delta") { full += event.text; if (onDelta) onDelta(full); }
      else if (event.type === "done") result = event;
      else if (event.type === "error") throw new Error(event.message);
    }
  }
  if (!result) throw new Error("流式返回不完整");
  return result;
}

$("#note-file").addEventListener("change", async (e) => {
  const files = Array.from(e.target.files || []);
  e.target.value = "";
  await extractNoteFiles(files);
});

$("#tutor-images").addEventListener("change", (e) => {
  const files = Array.from(e.target.files || []);
  e.target.value = "";
  for (const f of files) {
    if (state.tutorImages.length >= 4) { toast("最多附带 4 张图片", "error"); break; }
    if (f.size > 8 * 1024 * 1024) { toast(`《${f.name}》超过 8MB，换小一点的图片`, "error"); continue; }
    state.tutorImages.push(f);
  }
  renderTutorAttachments();
});

$("#tutor-files").addEventListener("change", (e) => {
  const files = Array.from(e.target.files || []);
  e.target.value = "";
  for (const f of files) {
    if (state.tutorFiles.length >= 3) { toast("最多附带 3 个文档", "error"); break; }
    if (f.size > 20 * 1024 * 1024) { toast(`《${f.name}》超过 20MB，换小一点的文档`, "error"); continue; }
    state.tutorFiles.push(f);
  }
  renderTutorAttachments();
});

$("#ask-tutor").addEventListener("click", async () => {
  const msg = $("#tutor-ask-msg");
  const q = $("#tutor-question").value.trim();
  if (!state.activeTutor) {
    msg.className = "msg error";
    msg.textContent = "先点某张导师卡片上的「向 TA 提问」选中导师";
    return;
  }
  if (!q) {
    msg.className = "msg error";
    msg.textContent = "先写问题";
    return;
  }
  const btn = $("#ask-tutor");
  try {
    btn.disabled = true;
    btn.textContent = "思考中…";
    msg.className = "msg";
    msg.textContent = "";
    const attPayload = { images: [], files: [], rich_layout: $("#tutor-rich").checked };
    for (const f of state.tutorImages) attPayload.images.push({ name: f.name, data: await fileToBase64(f) });
    for (const f of state.tutorFiles) attPayload.files.push({ name: f.name, data: await fileToBase64(f) });
    const cur = state.tutors.find((t) => t.id === state.activeTutor);
    $("#tutor-result").innerHTML = `<div class="card brief"><p class="section-title">${esc(cur ? cur.name : "导师")} 的回答</p><div class="md" id="tutor-answer-md"></div></div>`;
    let data;
    try {
      data = await tutorAskStream(state.activeTutor, q, (textSoFar) => {
        const md = $("#tutor-answer-md");
        if (md) md.innerHTML = mdToHtml(textSoFar);
      }, attPayload);
    } catch (streamErr) {
      data = await api("/api/tutor_ask", { id: state.activeTutor, question: q, ...attPayload });
    }
    renderTutorResult(data);
    $("#tutor-question").value = "";
    state.tutorImages = [];
    state.tutorFiles = [];
    renderTutorAttachments();
  } catch (err) {
    msg.className = "msg error";
    msg.textContent = err.message;
  } finally {
    btn.disabled = false;
    btn.textContent = "提问";
  }
});

(async function init() {
  try {
    const data = await api("/api/state");
    state.questions = data.questions;
    state.profile = data.profile;
    state.plan = data.plan;
    state.mastery = data.mastery || [];
    state.mock = data.mock;
    state.model = data.model;
    state.caps = data.caps || null;
    renderTutorCaps();
    $("#user-key").value = localStorage.getItem("llmKey") || "";
    renderStatus();
    renderQuiz();
    renderProfile();
    renderPlan();
    renderMastery(state.mastery);
    renderRadar(state.mastery);
    renderTimeline(state.plan, checkinEntries);
    loadMemory();
    loadTutors();
    const initial = location.hash.replace("#", "");
    if (["quiz", "profile", "plan", "chat", "checkin", "memory", "note", "tutors"].includes(initial)) switchTab(initial);
  } catch (err) {
    $("#status").textContent = "服务未启动：" + err.message;
  }
})();
