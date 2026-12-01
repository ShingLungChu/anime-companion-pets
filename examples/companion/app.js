(function () {
  "use strict";
  const element = id => document.getElementById(id);
  const canvas = element("pet-canvas");
  const player = new window.CompanionPetPlayer(canvas, { basePath: "/assets/pets" });
  const motionPreference = window.matchMedia("(prefers-reduced-motion: reduce)");
  const providerNames = { preview: "离线体验", doubao: "豆包 · 火山方舟 API", gemini: "Gemini API", grok: "Grok API" };
  const stateLabels = { idle: "在狗窝里休息", running: "正在认真思考", waiting: "等你继续聊聊", failed: "遇到了一点问题" };
  let history = [];
  let busy = false;
  let configured = false;
  let animate = !motionPreference.matches;
  let request = null;

  function petState(state) {
    player.setState(state, { autoplay: animate });
    const pet = window.CompanionPetPlayer.PETS[player.pet];
    element("pet-status").textContent = stateLabels[state];
    canvas.setAttribute("aria-label", pet.name + " · " + stateLabels[state]);
  }
  function syncMotion() { element("motion").textContent = player.playing ? "暂停动画" : "播放动画"; }
  canvas.addEventListener("petplaybackchange", syncMotion);
  canvas.addEventListener("petstatechange", syncMotion);
  canvas.addEventListener("peterror", event => { element("pet-status").textContent = event.detail.message; });
  motionPreference.addEventListener("change", event => {
    if (event.matches) { animate = false; player.pause(); }
  });
  element("motion").addEventListener("click", () => {
    animate = !player.playing;
    if (animate) player.play(); else player.pause();
  });
  element("pet-choice").addEventListener("change", event => {
    player.setPet(event.target.value);
    const pet = window.CompanionPetPlayer.PETS[player.pet];
    element("pet-title").textContent = pet.name + " · " + pet.breed;
    petState(player.state);
  });
  function feedback(message, error = false) {
    element("feedback").textContent = message;
    element("feedback").classList.toggle("error", error);
  }
  function appendMessage(role, content) {
    element("empty")?.remove();
    const item = document.createElement("div");
    item.className = "message " + role;
    const label = document.createElement("strong");
    label.textContent = role === "user" ? "你" : "小伙伴";
    const body = document.createElement("p");
    body.textContent = content;
    item.append(label, body);
    element("messages").append(item);
    item.scrollIntoView({ block: "nearest", behavior: "instant" });
    return item;
  }
  function requestHistory(content) {
    // Keep complete recent turns within the server's documented bounds.
    const recent = history.slice(-18);
    while (recent.length && recent.reduce((sum, item) => sum + item.content.length, content.length) > 22000) recent.splice(0, 2);
    while (recent.length && new TextEncoder().encode(JSON.stringify({ messages: [...recent, { role: "user", content }] })).length > 60000) recent.splice(0, 2);
    return [...recent, { role: "user", content }];
  }
  element("chat-form").addEventListener("submit", async event => {
    event.preventDefault();
    const text = element("message").value.trim();
    if (!text || busy || !configured) return;
    const outgoing = requestHistory(text);
    busy = true;
    element("send").disabled = true;
    element("clear").disabled = true;
    element("message").readOnly = true;
    element("send").textContent = "正在回应…";
    element("messages").setAttribute("aria-busy", "true");
    const userMessage = appendMessage("user", text);
    petState("running");
    feedback("正在等待回复…");
    request = new AbortController();
    const timer = setTimeout(() => request?.abort(), 75000);
    try {
      const response = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Companion-Client": "1" },
        body: JSON.stringify({ messages: outgoing }),
        signal: request.signal
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || "请求失败，请检查终端配置后重试。");
      if (typeof data.reply !== "string" || !data.reply.trim()) throw new Error("模型没有返回文字，请重试。");
      appendMessage("assistant", data.reply);
      // The visible transcript stays in the page; only bounded recent turns are sent.
      history = [...outgoing, { role: "assistant", content: data.reply.slice(0, 8000) }];
      element("message").value = "";
      petState("waiting");
      feedback("已收到回复，可以继续提问。");
    } catch (error) {
      userMessage.remove();
      petState("failed");
      feedback(error.name === "AbortError" ? "请求超时，请稍后重试。原消息已保留。" : error.message, true);
    } finally {
      clearTimeout(timer);
      request = null;
      busy = false;
      element("send").disabled = !configured;
      element("clear").disabled = false;
      element("message").readOnly = false;
      element("send").textContent = "发送消息";
      element("messages").removeAttribute("aria-busy");
      element("message").focus();
    }
  });
  element("clear").addEventListener("click", () => {
    if (busy) return;
    history = [];
    element("messages").replaceChildren();
    element("message").value = "";
    feedback("已开始新对话。");
    petState("idle");
    element("message").focus();
  });
  async function initialize() {
    try {
      const response = await fetch("/api/config");
      if (!response.ok) throw new Error("无法读取配置。请通过启动脚本打开此页面。");
      const config = await response.json();
      configured = Boolean(config.configured);
      element("connection").textContent = (providerNames[config.provider] || config.provider) + (config.model ? " · " + config.model : "") + (configured ? " · 已就绪" : " · 尚未配置完成");
      element("privacy").textContent = config.provider === "preview"
        ? "离线体验返回固定示例回复，不连接 AI 服务，也不产生 API 费用。"
        : "发送后会把本轮问题及近期对话交给所选平台，API 用量按该平台规则计费。";
      if (!configured) feedback("请在终端配置 " + (config.missing || []).join("、") + " 后重启服务。", true);
      element("send").disabled = !configured;
    } catch (error) { feedback(error.message, true); }
  }
  window.addEventListener("pagehide", event => {
    if (!event.persisted) { request?.abort(); player.destroy(); }
  });
  syncMotion();
  initialize();
})();
