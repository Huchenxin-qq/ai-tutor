/* 语音输入插件（可选）：给页面里的多行输入框加一个 🎤 按钮。
   用浏览器自带的 SpeechRecognition（Edge / Chrome，zh-CN）。
   不点就不调用；浏览器不支持时只在按钮上提示，不影响打字。 */
(function () {
  "use strict";
  const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  let active = null;

  function attach(textarea) {
    if (!textarea || textarea.dataset.voiceAttached) return;
    textarea.dataset.voiceAttached = "1";
    const wrap = document.createElement("div");
    wrap.className = "voice-field";
    textarea.parentNode.insertBefore(wrap, textarea);
    wrap.appendChild(textarea);
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "voice-btn";
    btn.title = SR ? "语音输入（点一下开始说话，再点一下停止）" : "当前浏览器不支持语音识别（请用 Edge / Chrome）";
    btn.setAttribute("aria-label", "语音输入");
    btn.textContent = "🎤";
    btn.addEventListener("click", () => toggle(textarea, btn));
    wrap.appendChild(btn);
  }

  function toggle(textarea, btn) {
    if (!SR) {
      btn.title = "当前浏览器不支持语音识别（请用 Edge / Chrome）";
      btn.classList.add("voice-warn");
      setTimeout(() => btn.classList.remove("voice-warn"), 1200);
      return;
    }
    if (active && active.textarea === textarea) {
      try { active.recognition.stop(); } catch (e) { /* ignore */ }
      return;
    }
    if (active) { try { active.recognition.stop(); } catch (e) { /* ignore */ } }
    const recognition = new SR();
    recognition.lang = "zh-CN";
    recognition.interimResults = true;
    recognition.continuous = false;
    const base = textarea.value;
    recognition.onresult = (event) => {
      let text = "";
      for (let i = event.resultIndex; i < event.results.length; i++) text += event.results[i][0].transcript;
      textarea.value = base + text;
      textarea.dispatchEvent(new Event("input", { bubbles: true }));
    };
    recognition.onerror = (event) => {
      btn.title = "语音识别失败：" + (event.error || "unknown");
      btn.classList.remove("listening");
    };
    recognition.onend = () => {
      btn.classList.remove("listening");
      if (active && active.recognition === recognition) active = null;
    };
    active = { recognition, textarea };
    btn.classList.add("listening");
    try {
      recognition.start();
    } catch (err) {
      btn.classList.remove("listening");
      btn.title = "语音识别启动失败：" + err.message;
      active = null;
    }
  }

  function attachAll() {
    document.querySelectorAll("textarea:not([data-no-voice])").forEach(attach);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", attachAll);
  else attachAll();

  window.voiceInputPlugin = { attach, attachAll, supported: Boolean(SR) };
})();
