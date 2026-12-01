# 豆包与 TRAE：客户端安装路径和命令示例

核查日期：2026-12-02。本文检查官方公开文档与当前仓库文件，没有安装 CLI、登录开发者账号、上传素材、发布插件或调用收费接口。

**当前仓库是宠物素材包与浏览器播放器，还没有可安装的豆包插件或 TRAE `.vsix`。** 因此，现在可以运行本地宠物预览；要让宠物出现在官方客户端内，还需要开发对应插件。把仓库压缩成 ZIP、上传 PNG，或安装一个 CLI，都不会自动完成这一步。

| 目标 | 现在可执行的路径 | 完成后能得到什么 |
| --- | --- | --- |
| 立即查看四只宠物 | 打开本地演示，或运行下方 HTTP 服务 | 独立浏览器页面，无须 API 密钥 |
| 开发豆包客户端内的宠物界面 | 用官方 `dbx` 创建应用插件工程，再适配素材与播放逻辑 | 初始工程及调试环境；仍需实现宠物界面 |
| 使用 TRAE 自带桌宠 | 在设置中启用 TRAE 宝 | 官方内置宠物；不是本项目的四只狗 |
| 把本项目放进 TRAE 扩展面板 | 开发并验证 Webview 扩展，打包后通过菜单导入 `.vsix` | 自建扩展界面；不是替换 TRAE 宝皮肤 |

## 现在运行：本地宠物预览

在本仓库根目录打开终端，运行：

```sh
python -m http.server 8000 --bind 127.0.0.1
```

然后在浏览器打开 [本地预览](http://127.0.0.1:8000/demo/)。保持终端运行，结束时按 `Ctrl+C`。Windows 已安装 Python 启动器但没有 `python` 命令时，可以使用：

```powershell
py -3 -m http.server 8000 --bind 127.0.0.1
```

也可以直接打开 [demo/index.html](../demo/index.html)。HTTP 服务只监听本机；网页不接入豆包或 TRAE，也不会自动跟随它们的对话状态。可以在 TRAE 的终端中启动上述服务，再用浏览器查看。现有功能与播放器接口见[本地预览与播放器接入](player-integration.md)。

## 豆包：创建插件工程与客户端预览

豆包开放平台区分插件和应用：插件把自有服务接入豆包，应用则把豆包能力接入自有产品。官方插件文档提供 MCP Apps、应用插件等界面扩展；这些是开发入口，没有把本项目的精灵图格式列为可直接安装的宠物包。详见[官方：什么是插件](https://open.doubao.com/document/plugin-docs-center/getting-started/what-is-plugin)。

### 新版插件工程的命令示例

以下选择官方新版 `plugin-docs-center` 文档的 **RC 工具链**，会安装开发工具并创建一个新工程，**不会把当前素材安装进豆包**。先准备 Node.js 22.13.1 或更高版本、npm、pnpm，以及有相应权限的豆包开发者账号。请在准备存放新工程的父目录运行，并确保不存在同名目录。

```sh
node --version
npm --version
pnpm --version

npm install -g @doubao-dev/cli@rc --registry=https://registry.npmjs.org
dbx --version
dbx --help

dbx auth login
dbx auth status

dbx init anime-companion-pets-doubao --type public --app
cd anime-companion-pets-doubao
dbx dev --app
```

登录需要在浏览器完成授权。新版工程使用根目录 `plugin.json`，App 前端位于 `com.doubao/app/`，业务 Skill 位于 `skills/<名称>/SKILL.md`。`--type public` 选择公开发布类型，不代表已经发布。CLI 安装、登录和初始化参数依据[官方：CLI 安装与配置（dbx）](https://open.doubao.com/document/plugin-docs-center/build/prepare-dev-env-dbx-cli)；新版 `dbx dev --app` 依据[官方：应用插件示例的新版结构说明](https://open.doubao.com/document/plugin-docs-center/getting-started/demo)。

服务启动后，以终端输出的完整调试地址为准；若交互控制台提供 `web`，在该控制台输入它以打开 Web 模拟器。随后需要实现宠物页面或卡片、接入所选 PNG 和状态数据，并验证宿主框架中的动画、资源加载与生命周期。现有 `demo/pet-player.js` 使用浏览器 Canvas，不能未经验证就承诺直接在豆包应用插件运行时中运行。[官方：应用插件示例](https://open.doubao.com/document/plugin-docs-center/getting-started/demo)

**版本边界：** 官方另有 `apps-plugin/docs` 文档，使用 `npm install -g @doubao-dev/cli`、`dbx init <name>` 和根目录 `manifest.yaml` 的流程。它与上面的 RC 包结构不同，不要拼接两套初始化、构建参数或目录。执行前保存 `dbx --version` 输出，并以所装版本的 `dbx --help` 和配套官方文档核对命令。此处不提供未经新版文档确认的自动上传或发布脚本。[官方：另一套应用插件 CLI 安装说明](https://open.doubao.com/apps-plugin/docs/development-tools/installation)

### 在豆包 App 内体验的前置条件

官方应用插件的真机预览流程要求已有构建成功的插件版本。开发者在平台中选择该版本并获取体验二维码；豆包 App 登录账号需是应用成员，或已加入体验白名单。扫码确认插件及版本后，通过应用插件 Debugger 发起测试请求。这是开发版本的预览流程，不是导入 PNG 的菜单，也不是已完成上架的证明。[官方：真机预览](https://open.doubao.com/apps-plugin/docs/development-tools/device-debugging)

本仓库尚无这样的插件版本、体验二维码或安装链接。若要交付可在豆包内使用的宠物，还需要完成宿主界面适配、插件配置、调试和相应发布流程。普通 `python -m http.server` 地址只能给本机浏览器预览，不能当作已部署的豆包插件服务。

## TRAE：内置宠物与本地 VSIX 扩展

### 启用官方 TRAE 宝

在 IDE 窗口或 Agent 窗口中进入 **设置 → 桌面悬浮球**，打开 **启用桌面悬浮球 / 宠物**，再选择 **TRAE 宝**。官方文档还提供大小和浮窗面板类型设置，但没有列出自定义 PNG、精灵图或本项目宠物包的导入入口。因此不能把启用 TRAE 宝写成安装本项目素材。[官方：桌面悬浮球 / 宠物](https://docs.trae.cn/ide_desktop-companion-robot)

### 安装已经开发完成的扩展

TRAE 官方确认的本地扩展路径是：

1. 点击左侧的 **扩展** 图标。
2. 在扩展面板左上角点击 **··· → 从 VSIX 安装**。
3. 选择开发者提供的 `.vsix` 文件，完成后检查已安装列表。

官方也支持把 `.vsix` 拖入扩展面板，并提示依赖新版 VS Code API 的扩展可能与 TRAE 不兼容。[官方：扩展市场](https://docs.trae.cn/ide_manage-extensions)

本次没有在已查阅的 TRAE 官方文档或对 `docs.trae.cn` 的定向查询中找到 `trae --install-extension` 或 `trae-cn --install-extension` 的确认说明，所以本文不把它们作为已验证的安装命令。这不等于证明所有版本都不支持该参数；若未来使用本机 CLI，应先查看该版本帮助并实测。也不要用 VS Code 的 `code --install-extension` 冒充 TRAE 安装命令。

本仓库目前没有 `.vsix`、扩展清单或发布 ID，不能虚构一个包名执行安装。后续最小实现可以用 VS Code Webview 承载播放器，再验证 TRAE 的兼容性、资源 URI 和页面生命周期；Webview 可加载本地图片并执行脚本，但需要扩展代码配置资源和权限。[官方：VS Code Webview API](https://code.visualstudio.com/api/extension-guides/webview)

在完成这些适配之前，使用本页第一节的本地预览即可。该页面可以与 TRAE 并排显示；要响应 TRAE 内部任务、对话或桌宠切换，还需要另行确认并实现相应接口。

## 本文命令的验证范围

- 本地预览命令对应仓库已有静态页面，无须构建。
- 豆包命令逐项对应上述官方文档，但本次未安装 RC 包或使用账号执行；不能据此宣称插件已创建或在客户端验收通过。
- TRAE 安装说明以官方菜单路径为准；当前没有本项目的扩展包可供安装。
- 完整平台差异见[平台兼容性与接入路径](platform-compatibility.md)。本文只处理豆包与 TRAE 的客户端入口，不把模型 API 接入等同于官方客户端宠物安装。
