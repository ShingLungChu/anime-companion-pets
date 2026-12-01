# Anime Companion Pets · 日漫犬宠物素材

四只具有统一日漫配色的动画犬宠物：边牧「墨墨」、雪纳瑞「胡椒」、金毛「暖暖」、哈士奇「冰冰」。项目提供可复用的透明精灵图、单宠动作、双宠切换素材和无需 API 密钥的本地预览页。

![四只宠物等待回应](previews/four-pets-waiting.gif)

## 快速预览

直接用浏览器打开 [`demo/index.html`](demo/index.html)，选择宠物和动作。页面不依赖 CDN、账号或付费模型接口。

也可以在仓库根目录运行：

```sh
python -m http.server 8000 --bind 127.0.0.1
```

然后访问 <http://127.0.0.1:8000/demo/>。如需集成到自己的应用，参阅 [播放器接入说明](docs/player-integration.md)。

## 项目内容

需要连接豆包、Gemini 或 Grok？参阅 [各平台安装与启动示例](docs/installation.md)。Windows 可先运行 `python scripts/start_companion.py --provider preview` 体验独立宠物聊天页；在线模式会提示填写模型 ID 和 API Key。TRAE 的运行方式及豆包官方插件开发命令也在该文档中。示例不会替换官方客户端的桌宠。

| 内容 | 规格 |
| --- | --- |
| 宠物 | 4 款，统一日漫线稿、柔和赛璐璐配色 |
| 单宠精灵图 | 每款透明 PNG，1536 × 2288，8 列 × 11 行 |
| 单格尺寸 | 192 × 208，73 个有效帧，15 个透明空格 |
| 单宠动作 | 待机睡觉、左右奔跑、挥爪、跳跃、失败反应、等待回应、思考工作、检查 |
| 视线 | 16 个顺时针方向 |
| 切换动画 | 12 个有向组合，每段 7.2 秒、20 fps、640 × 400 |
| 生产素材 | 透明动作条、逐帧 PNG、共享玩具与狗窝、源图和生成提示词 |
| 校验 | 文件存在、PNG 尺寸、摘要、帧数和切换组合完整性 |

具体帧序、节奏与锚点见 [动作规格](docs/animation-spec.md) 和 [`asset-manifest.json`](asset-manifest.json)。

## 动画设计

等待回应时，宠物在原地转一圈、轻跳，然后面向用户抬爪请求回应；待机时蜷在狗窝里睡觉。

切换时，第一人称用户把玩具轻抛到画面中间，两只宠物从左右追近；新宠物低头咬住玩具并抬头。用户用自然长度的手臂轻摸旧宠物的头，旧宠物在画面内慢走几步后淡出。整个追逐和拾取过程保留完整身体。

![中央拾取与摸头告别切换预览](previews/switches/switch-demo.gif)

双宠转场需要同时渲染两只宠物、道具和手部的播放器。本项目提供视频预览与图层、位置、时序数据；示例页面播放的是成片视频，原生客户端中的双宠转场仍需额外适配。

## 在其他 AI 平台中使用

素材可以由自建网页、桌面应用或插件播放，并与不同 AI 后端配合。模型负责对话，应用负责动画状态和显示，两者可以独立替换。

| 平台 | 已确认的接入方向 | 需要注意 |
| --- | --- | --- |
| 豆包 | 自建应用调用 API；开发承载宠物界面的插件 | 插件界面需要开发；未确认直接导入本项目桌宠包 |
| TRAE | 已有内置 TRAE 宝；可研究 `.vsix` 扩展/Webview | 未确认支持替换内置宠物精灵图，扩展兼容性需要实测 |
| Gemini | 自建宠物界面连接 Gemini API | Apps Avatar 和企业 Live Avatar 不是本项目的精灵图播放器 |
| Grok | 自建宠物界面连接 API；Bot 可使用静态头像 | 静态头像上传不等于支持九状态动画或桌面悬浮宠物 |

详见 [平台兼容性核查及官方来源](docs/platform-compatibility.md)，核查日期为 2026-12-02。`demo/` 素材预览不发送模型请求；新增 `examples/companion/` 配合本机 Python 服务可按需连接豆包、Gemini 或 Grok API，具体命令见 [安装与启动指南](docs/installation.md)。

## 文件结构

```text
assets/
  pets/                 # 每款宠物的图集、布局、时序、透明动作层
  shared/               # 狗窝、玩具、手部与短袖段
  transitions/          # 双宠切换的时序与位置
previews/               # GIF、MP4 和分镜
sources/                # 生成源图与精简提示词
demo/                   # 本地浏览器演示与通用播放器
examples/companion/     # 可连接模型 API 的独立宠物聊天页
docs/                   # 动作规格、平台核查、播放器接入
scripts/validate_assets.py
scripts/serve_companion.py
scripts/start_companion.py
scripts/start-companion.ps1
scripts/start-companion.sh
asset-manifest.json     # 相对于仓库根目录的资源清单
```

## 检查素材

Python 3.10 或更新版本即可，无需安装第三方依赖：

```sh
python scripts/validate_assets.py
```

播放器的时序、单次动作结束、快速切犬和减少动态效果检查使用 Node.js 18 或更新版本：

```sh
node tests/pet-player.cjs
```

独立聊天服务的请求校验、路径保护、各平台协议和错误处理使用模拟上游检查，不调用收费 API：

```sh
python -m unittest discover -s tests -p "test_companion_*.py"
```

GitHub Actions 会在提交和拉取请求中运行同一检查。原始设计流程另已完成图集质量和方向检查、十二段视频完整解码以及关键画面复核；这里的便携校验器负责防止资源遗漏和发布过程中发生损坏。

## 来源与许可

本项目统一采用 [MIT 许可证](LICENSE)，适用于代码、文档、美术素材、动画、源图和生成提示词。允许商业使用、修改和再分发，须在副本或实质性部分中保留版权声明和许可声明。

宠物和道具使用内置图像生成工具创作，源图与提示词保存在 `sources/`。素材来源与许可范围见 [NOTICE.md](NOTICE.md)。仓库不保存账户宠物 ID、上传会话、密钥或本机部署路径。

当前版本：**0.1.0**。后续变更记录在 [CHANGELOG.md](CHANGELOG.md)。
