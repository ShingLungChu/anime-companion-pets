(function () {
  "use strict";
  const canvas = document.getElementById("pet-canvas");
  const state = document.getElementById("state");
  const playback = document.getElementById("playback-status");
  const toggle = document.getElementById("play-toggle");
  const direction = document.getElementById("look-direction");
  const lookControls = document.getElementById("look-controls");
  const description = document.getElementById("state-description");
  const pets = window.CompanionPetPlayer.PETS;
  const descriptions = {
    idle: "蜷在柔软的狗窝里，安静呼吸，偶尔动动耳朵。",
    waiting: "原地转一小圈，轻轻跃起，再抬爪等你的回应。",
    running: "专注地想一想，陪你一起把任务向前推进。",
    review: "认真看看刚刚完成的工作。",
    waving: "挥挥前爪，向你打个招呼。",
    jumping: "轻快跃起，然后稳稳落地。",
    "running-right": "迈开小步，朝右边跑。",
    "running-left": "迈开小步，朝左边跑。",
    failed: "遇到一点小挫折，整理心情再出发。",
    look: "选择一个方向，查看对应的视线姿态。"
  };
  let player;
  let loadError = false;

  function sync() {
    const look = player.state === "look";
    toggle.disabled = look || loadError || !player.image;
    toggle.textContent = look ? "视线姿态" : player.playing ? "暂停动作" : "播放动作";
    if (loadError) return;
    playback.textContent = !player.image ? "正在加载" + pets[player.pet].name + "…" : look ? "当前为静态视线姿态" : player.playing ? "正在播放 · 循环预览" : "已暂停";
    canvas.setAttribute("aria-label", pets[player.pet].name + " · " + state.options[state.selectedIndex].text + (look ? " · " + direction.options[direction.selectedIndex].text : ""));
  }

  canvas.addEventListener("petloading", () => {
    loadError = false;
    playback.classList.remove("error");
    if (player) sync();
  });
  canvas.addEventListener("petready", sync);
  canvas.addEventListener("petstatechange", sync);
  canvas.addEventListener("petplaybackchange", sync);
  canvas.addEventListener("peterror", event => {
    loadError = true;
    playback.textContent = event.detail.message;
    playback.classList.add("error");
    toggle.disabled = true;
  });
  player = new window.CompanionPetPlayer(canvas);
  sync();
  const motion = window.matchMedia("(prefers-reduced-motion: reduce)");
  document.getElementById("motion-note").hidden = !motion.matches;
  motion.addEventListener("change", event => { document.getElementById("motion-note").hidden = !event.matches; });

  document.querySelectorAll("[data-pet]").forEach(button => {
    button.addEventListener("click", () => {
      document.querySelectorAll("[data-pet]").forEach(other => other.setAttribute("aria-pressed", String(other === button)));
      const pet = pets[button.dataset.pet];
      document.getElementById("pet-caption").textContent = pet.name + " · " + pet.breed;
      player.setPet(button.dataset.pet);
      sync();
    });
  });
  state.addEventListener("change", () => {
    lookControls.hidden = state.value !== "look";
    description.textContent = descriptions[state.value];
    if (state.value === "look") player.setLook(Number(direction.value));
    else player.setState(state.value);
  });
  direction.addEventListener("change", () => player.setLook(Number(direction.value)));
  toggle.addEventListener("click", () => { if (player.playing) player.pause(); else player.play(); });

  const from = document.getElementById("from-pet");
  const to = document.getElementById("to-pet");
  const video = document.getElementById("transition-video");
  const videoStatus = document.getElementById("transition-status");
  const playVideo = document.getElementById("play-transition");
  for (const [slug, pet] of Object.entries(pets)) {
    from.add(new Option(pet.name + " · " + pet.breed, slug));
    to.add(new Option(pet.name + " · " + pet.breed, slug));
  }
  from.value = "border-collie";
  to.value = "husky";
  function selectVideo() {
    if (from.value === to.value) to.value = Object.keys(pets).find(slug => slug !== from.value);
    for (const option of to.options) option.disabled = option.value === from.value;
    video.pause();
    video.src = "../previews/switches/" + from.value + "--" + to.value + ".mp4";
    video.setAttribute("aria-label", pets[from.value].name + "切换为" + pets[to.value].name + "的动画视频");
    videoStatus.classList.remove("error");
    videoStatus.textContent = "已选择：" + pets[from.value].name + " → " + pets[to.value].name + "。点击播放查看。";
  }
  from.addEventListener("change", selectVideo);
  to.addEventListener("change", selectVideo);
  video.addEventListener("error", () => {
    videoStatus.textContent = "视频未能加载。请检查完整素材目录，或用本地 HTTP 服务打开。";
    videoStatus.classList.add("error");
  });
  video.addEventListener("play", () => {
    player.pause();
    videoStatus.textContent = "正在播放：" + pets[from.value].name + " → " + pets[to.value].name;
  });
  video.addEventListener("ended", () => { videoStatus.textContent = "切换预览已结束，可以再次播放或选择其他伙伴。"; });
  playVideo.addEventListener("click", async () => {
    video.currentTime = 0;
    try { await video.play(); }
    catch (error) {
      videoStatus.textContent = "暂时无法播放，可使用视频自带的播放按钮重试。";
      videoStatus.classList.add("error");
    }
  });
  selectVideo();
  window.addEventListener("pagehide", event => {
    if (!event.persisted) player.destroy();
  });
})();
