const state = {
  questions: [], profile: null, plan: null, mastery: [], mock: true,
  model: "deepseek-chat", rating: "半懂",
};

const $ = (sel) => document.querySelector(sel);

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
    const meta = ROLE_META[role] || { name: role, icon: "•", cls: "subject" };
    const chip = document.createElement("span");
    chip.className = "chip";
    chip.textContent = `0${i + 1} · ${meta.name}`;
    chips.appendChild(chip);
  });
  root.appendChild(chips);

  Object.entries(data.answers).forEach(([role, text], i) => {
    const meta = ROLE_META[role] || { name: role, icon: "•", cls: "subject" };
    const block = document.createElement("div");
    block.className = "role-block " + meta.cls;

    const head = document.createElement("div");
    head.className = "role-head";
    head.innerHTML = `<span class="role-icon">${meta.icon}</span><h3>${meta.name}</h3><span class="role-idx">0${i + 1}</span>`;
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

  if (data.usage) {
    const usage = document.createElement("p");
    usage.className = "entry";
    usage.textContent = `本次 ${data.usage.calls} 次调用 · 输入 ${data.usage.prompt_tokens} / 输出 ${data.usage.completion_tokens} tokens`;
    root.appendChild(usage);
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

document.querySelectorAll(".steps button").forEach((btn) => {
  btn.addEventListener("click", () => {
    switchTab(btn.dataset.tab);
    if (btn.dataset.tab === "memory") loadMemory();
  });
});

async function loadMemory() {
  const box = $("#memory-box");
  try {
    const data = await api("/api/memory");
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
          if (!confirm(`删除 #${entry.id}？`)) return;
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
  try {
    box.className = "card";
    box.textContent = "生成中…";
    const data = await api("/api/plan", {});
    state.plan = data.plan;
    renderPlan();
  } catch (err) {
    box.textContent = err.message;
  }
});

async function askStream(question, consent) {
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
    body: JSON.stringify({ question, consent_sensitive: consent }),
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
      } else if (event.type === "role") {
        data.roles.push(event.role);
        data.answers[event.role] = event.text;
        renderChat(data);
      } else if (event.type === "role_error") {
        data.answers[event.role] = `（该角色失败：${event.message}）`;
        data.roles.push(event.role);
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
  try {
    await askStream(question, consent);
  } catch (err) {
    try {
      renderChat(await api("/api/ask", { question, consent_sensitive: consent }));
    } catch (fallbackErr) {
      $("#chat-result").innerHTML = `<p class="msg error">${fallbackErr.message}</p>`;
    }
  }
});

$("#clear-profile").addEventListener("click", async () => {
  if (!confirm("删除画像？删除后可以重新做问卷，记忆条目不受影响。")) return;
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

(async function init() {
  try {
    const data = await api("/api/state");
    state.questions = data.questions;
    state.profile = data.profile;
    state.plan = data.plan;
    state.mastery = data.mastery || [];
    state.mock = data.mock;
    state.model = data.model;
    $("#user-key").value = localStorage.getItem("llmKey") || "";
    renderStatus();
    renderQuiz();
    renderProfile();
    renderPlan();
    renderMastery(state.mastery);
    loadMemory();
    const initial = location.hash.replace("#", "");
    if (["quiz", "profile", "plan", "chat", "checkin", "memory", "note"].includes(initial)) switchTab(initial);
  } catch (err) {
    $("#status").textContent = "服务未启动：" + err.message;
  }
})();
