# 本地预览与播放器接入

这套素材可以显示在你自己控制的网页、桌面壳应用或智能体前端中。仓库的 `demo/` 提供一个不调用模型、没有外部依赖的示例：四只宠物、九种单宠动作、十六个视线姿态，以及十二个切换视频。它不改变豆包、TRAE、Gemini 或 Grok 官方客户端。各平台可用能力见[平台兼容性](platform-compatibility.md)。

## 打开预览

直接双击 `demo/index.html` 即可。页面使用普通脚本和相对资源路径，不需要构建、不请求 CDN，也不读取本地账户信息。请保留 `demo/`、`assets/`、`previews/` 之间的目录关系。

如果浏览器限制本地视频加载，在仓库根目录启动本地服务：

```sh
python -m http.server 8000 --bind 127.0.0.1
```

随后打开 `http://127.0.0.1:8000/demo/`。停止服务时在启动它的终端按 `Ctrl+C`。无需 API 密钥。

预览默认循环播放动作；系统启用“减少动态效果”时默认暂停。点击“播放动作”可主动播放。视频只在点击播放后开始，且播放视频会暂停单宠动作，避免同时出现多处运动。

## 复用单宠播放器

`demo/pet-player.js` 通过 `window.CompanionPetPlayer` 暴露一个小型播放器，可作为普通 `<script>` 引入。

```html
<canvas id="pet" width="384" height="416" role="img" aria-label="边牧墨墨"></canvas>
<script src="demo/pet-player.js"></script>
<script>
  const pet = new CompanionPetPlayer(document.getElementById("pet"), {
    basePath: "assets/pets",
    pet: "border-collie"
  });

  pet.setState("running");              // 认真思考，不是跑步
  pet.setState("waiting");              // 请求用户回应
  pet.setState("jumping", { loop: false });
  pet.setLook(4);                        // 屏幕右方，静态视线姿态
  pet.setPet("husky");                  // 更换素材，保留当前状态
  pet.pause();
  pet.play();
  // 页面/组件卸载时：pet.destroy();
</script>
```

`basePath` 相对于承载页面，不是相对于脚本。四个可用角色标识为 `border-collie`、`schnauzer`、`golden-retriever`、`husky`。`setPet` 和 `setState` 会重置动画时钟，切换图集时使用加载代次检查，避免慢请求覆盖后选中的宠物。

### 用应用事件驱动动作

以下是接入建议，不是某个平台 SDK 的既有事件名：

| 你的应用事件 | 播放器调用 | 表现 |
| --- | --- | --- |
| 暂无任务 | `setState("idle")` | 狗窝睡眠 |
| 开始请求 / 正在生成 | `setState("running")` | 专注思考 |
| 需要用户确认或补充 | `setState("waiting")` | 转圈、轻跳、抬爪 |
| 正在复核结果 | `setState("review")` | 检查工作 |
| 欢迎用户 | `setState("waving", {loop:false})` | 挥爪 |
| 收到成功反馈 | `setState("jumping", {loop:false})` | 跳跃 |
| 请求失败 | `setState("failed", {loop:false})` | 受挫反应 |
| 向右 / 向左移动 | `setState("running-right")` / `setState("running-left")` | 定向跑动 |

由你的应用状态机发送明确事件即可，不需要让模型从文字猜测动作。模型 SDK 或 HTTP API 应由后端调用，前端只接收业务状态；不要把访问密钥放进这个静态演示或 Git 仓库。

`setState` 支持 `{loop:false}`，播放完最后一帧后停住并发出 `petanimationend`。应用可监听此事件回到合适的工作状态。默认循环有利于逐个观察素材，但不代表真实产品应该连续挥爪或跳跃。

```js
const canvas = document.getElementById("pet");
canvas.addEventListener("petanimationend", () => pet.setState("idle", { autoplay: true }));
canvas.addEventListener("peterror", event => console.warn(event.detail.message));
```

播放器还发出 `petloading`、`petready`、`petstatechange`、`petplaybackchange` 事件。`event.detail` 包含 `pet`、`state`、`playing`。加载失败时应用应显示提示，而非把空白画布当成成功。

### 图集与视线

图集为透明 PNG，1536 × 2288，共八列十一行，每格 192 × 208。前九行帧数依次为 `6, 8, 8, 4, 5, 8, 6, 6, 6`；最后两行是十六个静态视线方向。播放器只读取有效帧，不会播放每行尾部空白槽位。

`setLook(index)` 接受 `0–15`：从屏幕正上方开始，每步顺时针 22.5°，`4` 为屏幕右方，`8` 为下方，`12` 为左方。切回任意 `setState(...)` 即恢复动作模式。视线模式只显示所选帧，不自行转圈。

睡眠循环采用 5 秒节奏；等待回应为 1.72 秒，其中请求姿态停留 800 毫秒。这些是自建播放器的建议时序，不会修改其他宿主播放器的默认节奏。详细状态和素材路径见[动画规格](animation-spec.md)。

## 双宠切换

网页中的切换功能播放 `previews/switches/<旧宠物>--<新宠物>.mp4`，是已经合成的 7.2 秒视频，背景和字幕包含在视频中。它适合演示，不是透明桌面层，也不自动触发平台的宠物切换。

需要实际交互转场时，应另做播放器，按 `assets/transitions/timeline.json`、`placement.json` 依次组合两只狗、薄荷绿玩具、短袖手部图层。新宠物在中央可见地咬住玩具；旧宠物被第一人称用户摸头后短步告别并淡出。转场结束后，再把新宠物交回正常状态机。仓库保留透明动作条与逐帧 PNG，便于后续实现。

这版示例专注于素材预览与单宠动作复用，没有提供任何平台官方插件、桌面注入、聊天自动监听或后台常驻程序。

仓库另提供 `examples/companion/` 与 `scripts/serve_companion.py` 组成的独立宠物聊天示例，可以连接豆包、Gemini 或 Grok API。它复用本页介绍的播放器，以请求状态驱动动作；启动与配置见[各平台安装与启动示例](installation.md)。
