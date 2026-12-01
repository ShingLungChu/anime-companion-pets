/* Dependency-free sprite player. Classic script supports local file:// previews. */
(function (root) {
  "use strict";

  const PETS = Object.freeze({
    "border-collie": { name: "墨墨", breed: "边牧" },
    schnauzer: { name: "胡椒", breed: "雪纳瑞" },
    "golden-retriever": { name: "暖暖", breed: "金毛" },
    husky: { name: "冰冰", breed: "哈士奇" }
  });
  const STATES = Object.freeze({
    idle: { row: 0, durations: [900, 800, 800, 900, 500, 1100] },
    "running-right": { row: 1, durations: [120, 120, 120, 120, 120, 120, 120, 220] },
    "running-left": { row: 2, durations: [120, 120, 120, 120, 120, 120, 120, 220] },
    waving: { row: 3, durations: [140, 140, 140, 280] },
    jumping: { row: 4, durations: [140, 140, 140, 140, 280] },
    failed: { row: 5, durations: [140, 140, 140, 140, 140, 140, 140, 240] },
    waiting: { row: 6, durations: [240, 160, 160, 160, 200, 800] },
    running: { row: 7, durations: [120, 120, 120, 120, 120, 220] },
    review: { row: 8, durations: [150, 150, 150, 150, 150, 280] }
  });

  class CompanionPetPlayer {
    constructor(canvas, options = {}) {
      if (!canvas || typeof canvas.getContext !== "function") throw new TypeError("A canvas is required");
      this.canvas = canvas;
      this.context = canvas.getContext("2d");
      if (!this.context) throw new Error("Canvas 2D is unavailable");
      this.basePath = (options.basePath || "../assets/pets").replace(/\/$/, "");
      this.motionPreference = root.matchMedia("(prefers-reduced-motion: reduce)");
      this.playing = options.autoplay !== false && !this.motionPreference.matches;
      this.state = "idle";
      this.frame = 0;
      this.elapsed = 0;
      this.lastTime = null;
      this.raf = null;
      this.image = null;
      this.loop = true;
      this.generation = 0;
      this.destroyed = false;
      this._tick = this._tick.bind(this);
      this._onVisibility = () => {
        this.lastTime = null;
        if (document.hidden) this._cancel();
        else this._schedule();
      };
      this._onMotion = event => { if (event.matches) this.pause(); };
      document.addEventListener("visibilitychange", this._onVisibility);
      this.motionPreference.addEventListener("change", this._onMotion);
      this.setPet(options.pet || "border-collie");
    }

    _emit(type, extra = {}) {
      this.canvas.dispatchEvent(new CustomEvent(type, { detail: { pet: this.pet, state: this.state, playing: this.playing, ...extra } }));
    }

    _cancel() {
      if (this.raf !== null) root.cancelAnimationFrame(this.raf);
      this.raf = null;
    }

    _schedule() {
      if (!this.destroyed && this.playing && this.state !== "look" && this.image && !document.hidden && this.raf === null) {
        this.raf = root.requestAnimationFrame(this._tick);
      }
    }

    _resetClock() {
      this.frame = 0;
      this.elapsed = 0;
      this.lastTime = null;
      this._cancel();
    }

    setPet(slug) {
      if (!Object.prototype.hasOwnProperty.call(PETS, slug)) throw new RangeError("Unknown pet: " + slug);
      this.pet = slug;
      const lookFrame = this.state === "look" ? this.frame : 0;
      this._resetClock();
      this.frame = lookFrame;
      this.image = null;
      this._draw();
      this._emit("petloading");
      const generation = ++this.generation;
      const image = new Image();
      image.onload = () => {
        if (generation !== this.generation || this.destroyed) return;
        if (image.naturalWidth !== 1536 || image.naturalHeight !== 2288) {
          this._emit("peterror", { message: "素材尺寸不符合当前播放器布局。" });
          return;
        }
        this.image = image;
        this.lastTime = null;
        this._draw();
        this._schedule();
        this._emit("petready");
      };
      image.onerror = () => {
        if (generation !== this.generation || this.destroyed) return;
        this._emit("peterror", { message: "未能加载宠物素材，请保留项目目录结构，或使用本地 HTTP 服务打开。" });
      };
      image.src = this.basePath + "/" + slug + "/spritesheet.png";
      return this;
    }

    setState(state, options = {}) {
      if (!Object.prototype.hasOwnProperty.call(STATES, state)) throw new RangeError("Unknown state: " + state);
      this.state = state;
      this.loop = options.loop !== false;
      this._resetClock();
      if (typeof options.autoplay === "boolean") this.playing = options.autoplay;
      this._draw();
      this._schedule();
      this._emit("petstatechange");
      return this;
    }

    setLook(index) {
      if (!Number.isInteger(index) || index < 0 || index > 15) throw new RangeError("Look index must be 0–15");
      this.state = "look";
      this._resetClock();
      this.frame = index;
      this._draw();
      this._emit("petstatechange");
      return this;
    }

    play() {
      if (this.destroyed) return this;
      this.playing = true;
      this.lastTime = null;
      this._schedule();
      this._emit("petplaybackchange");
      return this;
    }

    pause() {
      this.playing = false;
      this.lastTime = null;
      this._cancel();
      this._emit("petplaybackchange");
      return this;
    }

    _tick(now) {
      this.raf = null;
      if (!this.playing || !this.image || this.state === "look" || this.destroyed) return;
      if (this.lastTime !== null) this.elapsed += Math.max(0, now - this.lastTime);
      this.lastTime = now;
      const durations = STATES[this.state].durations;
      if (this.loop) this.elapsed %= durations.reduce((total, value) => total + value, 0);
      let changed = false;
      while (this.elapsed >= durations[this.frame]) {
        this.elapsed -= durations[this.frame];
        if (this.frame === durations.length - 1 && !this.loop) {
          this.pause();
          this._emit("petanimationend");
          break;
        }
        this.frame = (this.frame + 1) % durations.length;
        changed = true;
      }
      if (changed) this._draw();
      this._schedule();
    }

    _draw() {
      const context = this.context;
      context.clearRect(0, 0, this.canvas.width, this.canvas.height);
      if (!this.image) return;
      const row = this.state === "look" ? 9 + Math.floor(this.frame / 8) : STATES[this.state].row;
      const column = this.state === "look" ? this.frame % 8 : this.frame;
      context.imageSmoothingEnabled = true;
      context.imageSmoothingQuality = "high";
      context.drawImage(this.image, column * 192, row * 208, 192, 208, 0, 0, this.canvas.width, this.canvas.height);
    }

    destroy() {
      this.destroyed = true;
      this.generation += 1;
      this._cancel();
      document.removeEventListener("visibilitychange", this._onVisibility);
      this.motionPreference.removeEventListener("change", this._onMotion);
      this.image = null;
      this._draw();
    }
  }

  CompanionPetPlayer.PETS = PETS;
  CompanionPetPlayer.STATES = STATES;
  root.CompanionPetPlayer = CompanionPetPlayer;
})(window);
