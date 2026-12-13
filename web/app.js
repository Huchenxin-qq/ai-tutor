const state = { questions: [], profile: null, plan: null, mock: true, model: "deepseek-chat" };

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
  const res = await fetch(path, body
    ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }
    : {});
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
  box.className = "card";
  box.textContent = state.plan || "还没有计划，点上面的按钮生成。";
}

function renderChat(data) {
  const root = $("#chat-result");
  root.innerHTML = "";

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
    block.appendChild(document.createTextNode(text));
    root.appendChild(block);
  });

  if (data.context.length) {
    const list = document.createElement("ul");
    list.className = "slices";
    data.context.forEach((e, i) => {
      const li = document.createElement("li");
      li.innerHTML = `<span class="idx">0${i + 1}</span><span></span>`;
      li.lastChild.textContent = `#${e.id} ${e.text}`;
      list.appendChild(li);
    });
    root.appendChild(list);
  }

  const entry = document.createElement("p");
  entry.className = "entry";
  entry.textContent = `已回写一条经历 #${data.entry.id}`;
  root.appendChild(entry);
}

function switchTab(name) {
  document.querySelectorAll(".steps button").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === name);
  });
  document.querySelectorAll("main .panel").forEach((sec) => {
    sec.hidden = sec.id !== `tab-${name}`;
  });
}

document.querySelectorAll(".steps button").forEach((btn) => {
  btn.addEventListener("click", () => switchTab(btn.dataset.tab));
});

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

$("#ask").addEventListener("click", async () => {
  const question = $("#question").value.trim();
  if (!question) return;
  const root = $("#chat-result");
  root.innerHTML = '<p class="hint">思考中…</p>';
  try {
    renderChat(await api("/api/ask", { question }));
  } catch (err) {
    root.innerHTML = `<p class="msg error">${err.message}</p>`;
  }
});

$("#check").addEventListener("click", async () => {
  const note = $("#note").value.trim();
  const minutes = $("#minutes").value;
  const text = `学习 ${minutes || 0} 分钟${note ? "：" + note : ""}`;
  try {
    const data = await api("/api/checkin", { note: text, tags: ["打卡"] });
    $("#checkin-result").innerHTML = `<p class="entry">已记录 #${data.entry.id}：${data.entry.text}</p>`;
  } catch (err) {
    $("#checkin-result").innerHTML = `<p class="msg error">${err.message}</p>`;
  }
});

(async function init() {
  try {
    const data = await api("/api/state");
    state.questions = data.questions;
    state.profile = data.profile;
    state.plan = data.plan;
    state.mock = data.mock;
    state.model = data.model;
    renderStatus();
    renderQuiz();
    renderProfile();
    renderPlan();
  } catch (err) {
    $("#status").textContent = "服务未启动：" + err.message;
  }
})();
