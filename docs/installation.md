# 各平台安装与启动示例

本项目提供四只宠物和一个独立宠物聊天页。**下面的启动脚本会在本机浏览器中运行宠物，能够连接豆包、Gemini 或 Grok API；它们不会替换这些官方客户端的界面，也不会安装透明桌面悬浮层。** TRAE 可作为运行项目的开发环境，目前没有为其打包 VSIX，也没有连接其内置 Agent。

若目标是把宠物显示在豆包 App 内，请看本文的「豆包官方客户端内的插件」；那是单独的插件开发路径。

## 1. 获取项目

需要 Git 和 Python 3.10 或更新版本，独立聊天示例只使用 Python 标准库，无须运行 `pip install` 或 `npm install`。

```powershell
git clone https://github.com/ShingLungChu/anime-companion-pets.git
cd anime-companion-pets
python --version
```

仓库目前为私有，克隆需使用有权限的 GitHub 账号。已经克隆的用户在工作区干净时运行 `git pull --ff-only` 更新即可。

## 2. Windows 一条命令启动

在仓库根目录运行以下命令之一。脚本自动选择空闲端口并打开浏览器；保持终端运行，停止时按 `Ctrl+C`。换平台时先停止当前服务，再运行另一条命令。

### 先做离线体验

```powershell
python scripts/start_companion.py --provider preview
```

不需要账号和密钥，回复是固定示例。可以检查宠物显示、输入、回应、换宠物、暂停动画和重新开始对话。

### 豆包：连接火山方舟 API

```powershell
python scripts/start_companion.py --provider doubao
```

按终端提示填写：

- `ARK_MODEL`：方舟控制台中可用的模型 ID 或推理接入点 ID。使用北京区域标准数据面支持的文本对话模型。
- `ARK_API_KEY`：火山方舟 API Key，输入时隐藏。

脚本启动后，页面顶部显示「豆包 · 火山方舟 API」。发送消息后才调用接口并按平台规则计费。这里连接的是标准方舟 API，不会读取豆包 App 登录态或历史对话，也不能把 App 会员或 Coding Plan 额度直接当作该 API 的授权。

请求地址：`https://ark.cn-beijing.volces.com/api/v3/chat/completions`。官方说明见 [Base URL 与鉴权](https://docs.volcengine.com/docs/ark/base-url-and-authentication?lang=zh) 和 [文本生成](https://docs.volcengine.com/docs/ark/text-generation?lang=zh)。

### Gemini

```powershell
python scripts/start_companion.py --provider gemini
```

填写 `GEMINI_MODEL` 和 `GEMINI_API_KEY`。模型 ID 应来自自己的 API 账户，支持 `generateContent`，且不要包含 `models/` 前缀。示例使用 `x-goog-api-key` 请求头与 `generateContent` 接口；这是独立聊天页，不是安装到 Gemini Apps 的 Gems 或 skills 中。[官方接口说明](https://aistudio.google.com/api-reference/generate-content/generate-content)

### Grok

```powershell
python scripts/start_companion.py --provider grok
```

填写 `XAI_MODEL` 和 `XAI_API_KEY`。示例使用推荐的 Responses API：`https://api.x.ai/v1/responses`，明确传入 `store: false`，由页面发送近期对话上下文。此选项不代表平台完全不处理数据；实际数据政策与计费以平台为准。[官方 Responses 说明](https://docs.x.ai/developers/model-capabilities/text/generate-text)

### TRAE

在 TRAE 打开本项目，在其 PowerShell 终端运行：

```powershell
python scripts/start_companion.py --provider preview
```

也可将 `preview` 换成 `doubao`、`gemini` 或 `grok`，使用上述独立 API 后端。页面会在浏览器打开，不会监听 TRAE 的对话或修改 TRAE 宝。没有提供 `-Provider trae`，因为本项目未接入经过核实的 TRAE 对话 API。

TRAE 的原生扩展需先开发 Webview 扩展并打包为 `.vsix`，再通过 **扩展 → ··· → 从 VSIX 安装** 导入。当前仓库没有这样的安装包；不使用未经官方文档确认的 `trae --install-extension` 命令。[官方扩展安装说明](https://docs.trae.cn/ide_manage-extensions)

## 3. macOS / Linux

在仓库根目录运行，四条命令任选其一：

```bash
python3 scripts/start_companion.py --provider preview
python3 scripts/start_companion.py --provider doubao
python3 scripts/start_companion.py --provider gemini
python3 scripts/start_companion.py --provider grok
```

在线模式会询问模型 ID 和密钥；密钥输入时隐藏，仅传给本次启动的进程，不写入文件。添加 `--no-browser` 可只打印地址而不自动打开浏览器。

## 4. 已有配置与其他入口

上面的 Python 启动器不受 PowerShell 的 `.ps1` 执行策略影响。如果已通过自己的密钥管理工具设置环境变量，可以直接运行服务端：

```powershell
python scripts/serve_companion.py --provider preview --open
```

在线模式可以先在当前终端配置环境变量。以下以豆包为例，密钥通过隐藏输入传入，不放入命令文字：

```powershell
$env:ARK_MODEL = Read-Host 'ARK_MODEL'
$secureKey = Read-Host 'ARK_API_KEY' -AsSecureString
$env:ARK_API_KEY = [Net.NetworkCredential]::new('', $secureKey).Password
$secureKey.Dispose()
try {
    python scripts/serve_companion.py --provider doubao --open
} finally {
    Remove-Item Env:ARK_API_KEY -ErrorAction SilentlyContinue
}
```

Gemini 使用 `GEMINI_MODEL`、`GEMINI_API_KEY` 和 `--provider gemini`；Grok 使用 `XAI_MODEL`、`XAI_API_KEY` 和 `--provider grok`。macOS/Linux 可通过自己的密钥管理工具设置同名环境变量，使用 `python3` 启动。

项目也保留薄包装脚本 `scripts/start-companion.ps1` 和 `scripts/start-companion.sh`，用于允许运行这些脚本的环境；它们都调用同一 Python 启动器。PowerShell 包装使用 `-Provider doubao`，Bash 包装使用 `doubao` 作为首个参数。若 `.ps1` 被策略阻止，直接使用本文的 Python 命令，不必修改系统设置。

配置检查不会调用 API：

```powershell
python scripts/serve_companion.py --provider doubao --check
```

它只检查本地配置格式，不验证密钥是否有效、模型权限、账户余额或网络。指定端口可加 `--port 8000`；若提示占用或 Windows 保留端口，省略参数让服务自动选择。

## 5. 豆包官方客户端内的插件

这是官方插件工程的开发示例，**不是本仓库的一键安装命令**。需要 Node.js 22.13.1 或更新版本、npm、pnpm 及有相应权限的豆包开发者账号。请在新的项目父目录执行，避免与素材仓库混在一起：

```powershell
npm install -g @doubao-dev/cli@rc --registry=https://registry.npmjs.org
dbx --version
dbx auth login
dbx init anime-companion-pets-doubao --type public --app
cd anime-companion-pets-doubao
dbx dev --app
```

这是官方新版 RC 工具链。`--type public` 选择插件类型，不会执行发布。创建工程后，仍需按宿主规范把宠物界面适配到 `com.doubao/app/`，配置 `plugin.json`、打包并完成开发版本预览；Canvas 播放器不能未经验证直接当作宿主兼容组件。需要官方客户端体验链接或二维码时，还须完成平台要求的构建与权限配置。

CLI 和插件流程可能随版本调整，不能混用旧 `manifest.yaml` 工程的构建指令。依据及完整步骤见[客户端安装路径](client-installation-paths.md)、[官方 dbx 安装与配置](https://open.doubao.com/document/plugin-docs-center/build/prepare-dev-env-dbx-cli)、[官方应用插件示例](https://open.doubao.com/document/plugin-docs-center/getting-started/demo)。本次只提供示例，没有执行工具安装、账号授权或插件发布。

## 行为与验证边界

- 默认显示边牧墨墨；可切换胡椒、暖暖、冰冰。无任务时睡觉，请求期间思考，收到回答后等待回应，失败时显示提示并保留输入。
- 聊天页的选择器直接切换单宠素材；12 段双宠切换视频仍在 `/demo/` 中查看，本次没有加入实时双宠转场。
- 对话只存于当前页面内存，刷新后清空；后端不保存历史。在线请求会发送本轮问题与有长度限制的近期对话，长回答的上下文最多保留 8000 字符。
- 密钥只留在本机服务进程，不返回给网页。服务绑定 `127.0.0.1`，不提供公网部署或远程多用户访问。
- 项目包含离线模式与模拟上游测试；没有用你的密钥发起收费请求。真实 API 是否可用需要由你的账户、模型权限、余额和网络共同决定。
- 平台原生宠物导入能力仍以[平台兼容性说明](platform-compatibility.md)为准。API 请求结构的官方依据见[接口核查](installation-api-research.md)。

本项目全部示例继续采用 [MIT 许可证](../LICENSE)。
