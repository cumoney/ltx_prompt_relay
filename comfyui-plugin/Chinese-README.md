# ComfyUI-PromptRelay agent 导入增强版说明

更新时间：2026-07-17

## 这是什么

这是 `ComfyUI-PromptRelay` 插件的一份增强版备份，适用于 ComfyUI 的 `提示词接力编码（时间轴）` 节点。

这次新增的重点是：让外部 agent 生成的提示词或 Markdown 镜头脚本，可以直接导入时间轴节点，并自动拆成：

- 上方：整段视频保持一致的全局固定提示词
- 下方：按镜头排列的分镜提示词和时长

## 新增功能

1. 导入镜头脚本弹窗会默认打开当前节点里已有的完整提示词。
2. 弹窗左侧新增历史记录，会保存最近导入过的文本。
3. 支持导入 Markdown 格式文本。
4. 导入时会自动写入 `global_prompt`、`local_prompts`、`segment_lengths` 和时间轴数据。
5. 增加外部 agent HTTP 调用入口、浏览器回执和离线待处理队列。
6. LTX 时间轴导入时按镜头时长和 FPS 自动归一到 `8n+1` 总帧；最多补 7 帧到最后一个收尾镜头，不压缩对白。

## 安装位置

把整个目录复制到 ComfyUI 的 custom nodes 目录中：

```text
ComfyUI/custom_nodes/ComfyUI-PromptRelay
```

你的服务器当前路径是：

```text
E:\AGI\app\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-PromptRelay
```

复制后必须重启 ComfyUI 以加载后端接口，并强制刷新浏览器页面以加载新版前端脚本。

## 外部 agent 调用方式（推荐）

普通 agent 无法直接执行浏览器的 `window` 对象。新版插件应使用 HTTP bridge：

**不需要安装 ComfyUI MCP。** 外部 agent 只要能访问 ComfyUI 的 HTTP 地址，就能调用 bridge。浏览器仍需打开目标工作流，因为时间轴节点属于浏览器前端；MCP 只是一种可选的 agent 接入方式，不是依赖项。

该接口沿用 ComfyUI 自身的网络访问边界，没有另加登录认证。请只在可信局域网内开放 ComfyUI，不要直接暴露到公网。

```bash
curl --noproxy '*' http://COMFYUI_HOST:8188/prompt-relay/health

curl --noproxy '*' -X POST http://COMFYUI_HOST:8188/prompt-relay/import \
  -H 'Content-Type: application/json' \
  --data-binary '{"markdown":"# Global Prompt\nStyle: ...\n\n# Shot Prompts\nShot 1 2s, prompt: ..."}'
```

POST 返回 202 只表示任务已接收。必须继续查询返回的 `status_url`；只有状态为 `applied` 才表示浏览器已实际写入节点。

- `queued`：浏览器未在线，任务等待领取。
- `dispatched`：已发给浏览器，尚未写入或回执。
- `applied`：已实际写入目标时间轴节点。
- `failed`：解析或写入失败，查看 error。

多个 ComfyUI 页面同时在线时，先从 health 读取 `client_ids`，POST 时指定 `client_id`。

## 浏览器页面内调用（备用）

只有 agent 确实能在 ComfyUI 页面里执行 JavaScript 时，才直接调用：

```js
window.PromptRelayTimelineAPI.importText(markdownText)
```

也可以发送浏览器事件：

```js
window.dispatchEvent(new CustomEvent("prompt-relay-import", {
  detail: { markdown: markdownText }
}))
```

如果页面里有多个 `提示词接力编码（时间轴）` 节点，可以指定节点 ID：

```js
window.PromptRelayTimelineAPI.importText(markdownText, {
  nodeId: 123
})
```

## 推荐输入模板

```markdown
# Global Prompt
Style: Describe the persistent visual style and image quality.
Environment: Describe the location, time, lighting, weather, and atmosphere that remain unchanged.
Character: Describe only stable visible identity, clothing, and appearance anchors.
Fixed props: Describe persistent objects, colors, materials, positions, and states.

# Shot Prompts
Shot 1 1.5s, prompt: Describe the first visible action, framing, and at most one camera movement.
Shot 2 3s, prompt: Continue from the previous ending state and describe the next visible change.
Shot 3 4.5s, prompt: The host turns toward the products, points with one hand, and says warmly in Mandarin: "直播间专属福利，全部都是地板价，喜欢别错过。" The camera settles into a stable medium close-up.
```

## 格式要求

- 自动注入稿默认使用英文；中文稿只供用户确认，不要拼进 payload。
- 中文对白保留中文原文，使用 `says ... in Mandarin: "中文对白"` 格式放在对应镜头内。
- 每个镜头必须有 `Shot 1`、`Shot 2` 这样的编号和正数时长，例如 `1.5s`、`3s`。
- 全局固定提示词写在第一个镜头之前；动作变化只写在分镜提示中。
- 时长应综合对白字数、语速、动作、情绪停顿、镜头运动和结尾收稳时间计算。
- 对已采用 LTX `8n+1` 帧规则的节点，插件会在导入时自动计算合法总帧。例如 15 秒 × 24fps = 360 内容帧，对应 `max_frames=361`。若内容帧不能整除 8，则向上补齐并把不足帧加入最后一个镜头的稳定停留。

## 已改动的关键文件

```text
agent_api.py
__init__.py
web/js/prompt_relay_timeline.js
web/js/structured_prompt_parser.js
```

## 验证状态

安装后建议先运行本地自动测试或基础语法检查。复制到服务器并重启 ComfyUI 后，访问 `/prompt-relay/health`，返回 200 且 `success: true` 表示后端 bridge 已加载。浏览器需刷新或重新打开目标工作流；取得一次 `applied` 回执后，才能确认完整自动注入链路。
