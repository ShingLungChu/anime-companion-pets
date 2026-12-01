# 豆包、Gemini、Grok：安装边界与 API 接入核查

核查日期：2026-12-02。对象是本项目的动画精灵图、动作状态及双宠转场。本文只依据官方公开文档；没有登录平台账户、安装客户端插件、上传素材或发送模型请求。下面的 PowerShell 示例是供用户配置后手动执行的 API 连通性示例，执行时会调用对应账户的模型服务，并按该账户的服务计费规则处理用量。日常使用请按主指南运行 `start_companion.py`，通过隐藏输入填写密钥并选择模型；不要把真实密钥直接写入终端命令历史。

## 原生宠物安装检查

本次未找到三家官方客户端直接安装本项目动画宠物包的公开格式或安装命令。这表示查阅范围内没有确认支持，不能据此断言任何版本都不支持。已确认的相关入口如下。

| 平台 | 官方文档确认的能力 | 对本项目的含义 |
| --- | --- | --- |
| 豆包 | 插件可组合 Skills、MCP、MCP Apps 和应用插件；MCP Apps 可提供对话内网页界面，应用插件可提供卡片和全屏页面。 | 需要另行开发豆包插件；现有 PNG、播放器或本地服务器不会自动成为可安装的豆包插件。 |
| Gemini | Gems 通过名称、指令和知识文件定制回答；个人账号从 2026 年 11 月起转向 skills。Apps Avatar 通过用户的面容、声音录制建立个人形象，用于图像和视频创作。 | 上述两种功能没有给出本项目精灵图帧序或动画宠物包的导入协议。 |
| Grok | Grok Bot 可上传自己的头像图片，桌面端要求小于 25 MB。 | 可把单张宠物图片用于头像；文档没有承诺解析整张精灵图、九状态动画或双宠转场。 |

来源：[豆包：什么是插件](https://open.doubao.com/document/plugin-docs-center/getting-started/what-is-plugin)、[Gemini：Use Gems](https://support.google.com/gemini/answer/15146780?hl=en)、[Gemini：Create and use an avatar](https://support.google.com/gemini/answer/16984474)、[Grok Bot：Create and manage Bots](https://docs.x.ai/grok-bot/bots)。豆包页面正文的直接抓取没有返回可读文本，本次以同一官方 URL 的搜索索引内容核对其能力列表；未使用第三方解读补足未知格式。

可以实际实施的接入方式是：本地程序播放宠物动画，服务器调用模型 API，并将文字回答返回本地界面。API 接入本身不证明官方客户端支持宠物安装。以下说明只覆盖该本地应用方案。

下列手动请求片段要求当前 PowerShell 已有相应环境变量。若参考安装指南第 4 节设置变量，只执行其中的输入配置行，随后运行本文请求片段；不要先执行该节的服务启动和 `finally` 清理部分。交互启动器只向自己的子进程传递配置，运行一次启动器不会为后续手动请求保留密钥。

## 豆包／火山方舟 API 检查

标准方舟 Chat API 使用 `POST https://ark.cn-beijing.volces.com/api/v3/chat/completions`。请求头是 `Authorization: Bearer <API Key>` 和 `Content-Type: application/json`。`messages` 与 `model` 必填；文本消息可以使用 `role` 和字符串 `content`。`model` 填账户已开通模型的 Model ID，也可填已配置的 Endpoint ID，不能把示例模型名当成每个账户都能调用的默认值。[官方：Chat API](https://docs.volcengine.com/docs/ark/chat-api?lang=zh)、[官方：Base URL 及鉴权](https://docs.volcengine.com/docs/ark/base-url-and-authentication?lang=zh)

本项目采用 `ARK_API_KEY` 与 `ARK_MODEL` 两个环境变量。`ARK_API_KEY` 沿用官方示例命名；`ARK_MODEL` 是本项目的配置约定，服务端把其值写入请求的 `model` 字段。开通服务和获取密钥应在自己的方舟账户完成。[官方：快速入门](https://docs.volcengine.com/docs/ark/quick-start?lang=zh)

```powershell
# 按 installation.md 第 4 节在当前终端隐藏输入配置变量；启动器不会持久保存变量。
# 以下开发者检查要求当前 PowerShell 已配置 ARK_API_KEY 与 ARK_MODEL。
$payload = @{
    model = $env:ARK_MODEL
    messages = @(@{ role = 'user'; content = 'Say hello briefly.' })
    stream = $false
} | ConvertTo-Json -Depth 10 -Compress
$response = Invoke-RestMethod -Method Post `
    -Uri 'https://ark.cn-beijing.volces.com/api/v3/chat/completions' `
    -Headers @{ Authorization = "Bearer $env:ARK_API_KEY" } `
    -ContentType 'application/json; charset=utf-8' `
    -Body ([Text.Encoding]::UTF8.GetBytes($payload))
$response.choices[0].message.content
```

非流式文本回答从 `choices[0].message.content` 读取。此示例使用标准数据面 API；Coding Plan 的 Base URL 和额度规则不同，不能把 Coding Plan 密钥或订阅额度直接视为本示例可用的授权。[官方：文本生成](https://docs.volcengine.com/docs/ark/text-generation?lang=zh)、[官方：Base URL 及鉴权](https://docs.volcengine.com/docs/ark/base-url-and-authentication?lang=zh)

## Gemini API 检查

官方当前 API 总览推荐新项目使用 Interactions API，但仍提供 `generateContent` 的 REST 参考。现有轻量对话适配可以继续按该参考实现；本文未把该接口描述为当前推荐的新项目入口。[官方：API reference](https://aistudio.google.com/api-reference)、[官方：generateContent](https://aistudio.google.com/api-reference/generate-content/generate-content)

REST 地址是 `POST https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent`，使用 `x-goog-api-key` 请求头。用户消息放入 `contents` 数组，每条包含 `role: "user"` 和 `parts: [{"text": "..."}]`；模型历史消息的角色是 `model`。系统指令可单独放在 `systemInstruction.parts`。本项目使用 `GEMINI_API_KEY` 和 `GEMINI_MODEL`，后者填写账户可用且支持此接口的模型 ID，不包含 `models/` 前缀。[官方：鉴权](https://aistudio.google.com/api-reference#authentication)、[官方：generateContent 请求结构](https://aistudio.google.com/api-reference/generate-content/generate-content)

```powershell
# 按 installation.md 第 4 节在当前终端隐藏输入配置变量；启动器不会持久保存变量。
# 以下开发者检查要求当前 PowerShell 已配置 GEMINI_API_KEY 与 GEMINI_MODEL。
$payload = @{
    contents = @(@{
        role = 'user'
        parts = @(@{ text = 'Say hello briefly.' })
    })
} | ConvertTo-Json -Depth 10 -Compress
$modelId = [Uri]::EscapeDataString($env:GEMINI_MODEL)
$response = Invoke-RestMethod -Method Post `
    -Uri "https://generativelanguage.googleapis.com/v1beta/models/${modelId}:generateContent" `
    -Headers @{ 'x-goog-api-key' = $env:GEMINI_API_KEY } `
    -ContentType 'application/json; charset=utf-8' `
    -Body ([Text.Encoding]::UTF8.GetBytes($payload))
$response.candidates[0].content.parts |
    Where-Object { $_.text -and -not $_.thought } |
    ForEach-Object { $_.text }
```

REST 回复文本位于 `candidates[].content.parts[].text`，不能按 Chat Completions 的 `choices` 结构读取。生产代码需要处理缺少候选项、没有文本和请求错误；被拦截的提示可能只返回 `promptFeedback`。本项目采用返回第一个候选项中的可显示文字这一实现策略。[官方：GenerateContentResponse](https://aistudio.google.com/api-reference/generate-content#Resource:GenerateContentResponse)

## Grok API 检查

官方已将 Chat Completions 标为 deprecated，并推荐 Responses API。因此，本项目的新适配应使用 `POST https://api.x.ai/v1/responses`。鉴权为 `Authorization: Bearer <XAI_API_KEY>`。将旧接口的 `messages` 改为 `input`，内容仍可为 `role` 与字符串 `content` 组成的消息数组；官方示例明确展示 `system` 和 `user` 消息。[官方：Chat Completions](https://docs.x.ai/developers/model-capabilities/legacy/chat-completions)、[官方：Generate text](https://docs.x.ai/developers/model-capabilities/text/generate-text)

本项目使用 `XAI_API_KEY` 与 `XAI_MODEL`。模型名称由用户根据自己的 API 账户填写。`store: false` 关闭该请求用于后续读取的服务器端存储；需要连续对话时，可由本地程序自行发送所需历史。API 的服务器端会话保存与历史计费有独立规则，不能把 `store: false` 解释为整个供应商完全不处理数据。[官方：Generate text](https://docs.x.ai/developers/model-capabilities/text/generate-text)、[官方：迁移到 Responses API](https://docs.x.ai/developers/model-capabilities/text/comparison)

```powershell
# 按 installation.md 第 4 节在当前终端隐藏输入配置变量；启动器不会持久保存变量。
# 以下开发者检查要求当前 PowerShell 已配置 XAI_API_KEY 与 XAI_MODEL。
$payload = @{
    model = $env:XAI_MODEL
    input = @(@{ role = 'user'; content = 'Say hello briefly.' })
    store = $false
} | ConvertTo-Json -Depth 10 -Compress
$response = Invoke-RestMethod -Method Post `
    -Uri 'https://api.x.ai/v1/responses' `
    -Headers @{ Authorization = "Bearer $env:XAI_API_KEY" } `
    -ContentType 'application/json; charset=utf-8' `
    -Body ([Text.Encoding]::UTF8.GetBytes($payload))
$response.output |
    Where-Object { $_.type -eq 'message' -and $_.role -eq 'assistant' } |
    ForEach-Object { $_.content } |
    Where-Object { $_.type -eq 'output_text' } |
    ForEach-Object { $_.text }
```

Responses API 的 REST 回复包含 `output` 数组。实现应遍历其中的 assistant `message`，提取 `content` 内 `type: "output_text"` 的 `text`；数组前部可能是其他类型，不能固定读取 `output[0]`。SDK 的 `response.output_text` 是便捷读取方式，不应把它当作原始 REST JSON 一定具有的顶层字段。[官方：Response structure](https://docs.x.ai/developers/model-capabilities/text/comparison#response-structure)

如需维护旧集成，Chat Completions 的历史路径仍为 `https://api.x.ai/v1/chat/completions`，请求字段为 `model`、`messages`、可选 `stream: false`，返回文字在 `choices[0].message.content`。本文记录该事实用于识别旧代码，不建议新示例选择该接口。[官方：Chat Completions](https://docs.x.ai/developers/model-capabilities/legacy/chat-completions)

## 本次验证范围

- 已核对官方端点、鉴权头、基本文本请求和回复结构，以及当前文档对新旧接口的描述。
- 三组 `*_MODEL` 环境变量都是本项目设计的配置入口，不是官方要求使用这些变量名；真正的协议要求是请求中传入有效模型标识。
- 没有持有或读取用户密钥，没有发送收费请求，未验证具体账户、地区、余额、模型权限、网络可达性、实际延迟或服务端成功返回。
- PowerShell 片段用于手动连通性检查；本次没有执行其中的网络请求。它们不安装豆包、Gemini 或 Grok 客户端宠物，也不宣称已完成插件适配。
- 本地模拟测试可以验证请求结构、回复解析和错误处理；只有用用户账户发起真实请求，才能验证该账户的端到端模型连通性。实施结果应区分这两类验证。
