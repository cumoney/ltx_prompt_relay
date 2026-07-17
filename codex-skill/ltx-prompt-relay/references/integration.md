# Prompt Relay integration

## 默认路径：HTTP bridge

普通 agent、MCP 和终端进程不能直接执行浏览器里的 `window.PromptRelayTimelineAPI`。增强插件提供服务器桥接：agent 向 ComfyUI POST 文本，服务器通过现有 WebSocket 交给浏览器，浏览器写入时间轴节点后回传状态。

用户不需要安装 ComfyUI MCP。任何能访问 ComfyUI HTTP 地址的 agent 或脚本都可以调用 bridge；MCP 只是可选调用方。浏览器必须打开目标工作流，以承载时间轴编辑器并回传实际写入结果。

HTTP bridge 只是执行通道，不是用户授权。调用前必须已经完成决策门：用户看过当前中文版提示词后，明确选择“注入当前版”。如果用户选择继续修改、提出改动、没有明确选择注入，或 payload 后续发生任何修改，都不能沿用旧授权。

agent 环境如果提供弹窗选择、用户输入选择、`request_user_input` 或等价能力，必须优先用弹窗完成这个决策门；只有没有弹窗能力时才退回文字询问。

```text
agent -> POST /prompt-relay/import -> ComfyUI server
      -> WebSocket event -> browser timeline editor
      -> POST acknowledgement -> status becomes applied/failed
```

### 健康检查

```bash
curl --noproxy '*' http://COMFYUI_HOST:8188/prompt-relay/health
```

重要字段：

- `browser_clients`：当前连接的 ComfyUI 浏览器页数量。
- `client_ids`：多个页面时用于选择目标。
- `pending_imports`：仍为 `queued/dispatched` 的任务数。
- `ready_for_automatic_import`：只有恰好一个浏览器 client 时为 true。

健康接口 404 表示插件后端 bridge 没有加载，通常需要安装新版插件并重启 ComfyUI；它不表示 ComfyUI 本身没运行。

### 推荐命令

```bash
python3 scripts/import_prompt.py payload.md \
  --base-url http://COMFYUI_HOST:8188 \
  --node-id 123 \
  --timeout 30
```

脚本绕过本机 HTTP proxy，先检查 bridge，再提交并轮询状态。退出码 0 和 `APPLIED` 是自动注入成功的唯一判据。

### 原始 HTTP

```bash
curl --noproxy '*' -X POST http://COMFYUI_HOST:8188/prompt-relay/import \
  -H 'Content-Type: application/json' \
  --data-binary '{"markdown":"# Global Prompt\nStyle: ...\n\n# Shot Prompts\nShot 1 2s, prompt: ...","node_id":123}'
```

返回 HTTP 202 只表示已接收。继续 GET 返回的 `status_url`，直到：

- `applied`：浏览器已写入节点，可以报告成功。
- `failed`：浏览器解析或应用失败，报告 `error`。
- `queued`：没有浏览器页面在线，等待页面连接领取。
- `dispatched`：已发送给某个页面，但尚未收到写入回执。

多个浏览器 client 在线且请求未指定 `client_id` 时，POST 返回 409，必须选择 health 中的一个 client，避免导错页面。

## 待处理队列

浏览器未打开时，服务器把任务保留为 `queued`。ComfyUI 页面随后连接后，会调用：

```text
GET /prompt-relay/import/pending?client_id=<browser-client-id>
```

页面领取任务并在时间轴节点可用时应用。任务只保留有限时间；agent 仍需轮询并以 `applied` 为准。

## 输入格式

```text
# Global Prompt
English persistent prompt here.

# Shot Prompts
Shot 1 1.5s, prompt: English motion prompt here.
Shot 2 3s, prompt: She says softly in Mandarin: "中文原台词。"
```

每个 Shot 必须有正数时长。导入器按节点 `fps` 换算帧数，并同步 `global_prompt`、时间轴、`local_prompts`、`segment_lengths` 和 `max_frames`。中文确认稿和负向词不得进入 payload；只有 ASCII 双引号内的真实中文对白例外。

## 浏览器内备用路径

只有 agent 已能在 ComfyUI 页面执行 JavaScript 时才使用：

```js
window.PromptRelayTimelineAPI.importText(englishPayload)
window.PromptRelayTimelineAPI.importText(englishPayload, { nodeId: 123 })
```

页面事件入口仍保留：

```js
window.dispatchEvent(new CustomEvent("prompt-relay-import", {
  detail: { markdown: englishPayload }
}))
```

页面 API 的存在不能证明终端 agent 能调用它；不要把“扩展已加载”误写成“已注入”。

## 故障语义

- `/system_stats` 200、bridge health 404：ComfyUI 在跑，但插件后端未加载或版本旧。
- bridge health 200、`browser_clients=0`：服务器在线，但没有浏览器图编辑器接任务。
- `dispatched` 超时：页面在线，但目标节点未创建/未加载，或前端未刷新到新版。
- `failed`：读取服务器返回的 `error`，修正文档格式或节点目标。
- HTTP 409 且包含多个 `client_ids`：明确选择浏览器 client 后重试。

negative prompt 继续使用独立标准 `CLIPTextEncode`，不由 Prompt Relay bridge 管理。

需要走浏览器备用路径时，先检查当前 agent 会话实际提供的 Browser、Chrome、Computer Use、DevTools 或同等能力。skill 名称只是线索，不是能力探测结果；不得因为没有一个恰好叫 `agent-browser` 的 skill 就直接判定无法控制浏览器。
