# LTX Prompt Relay 中文说明

这个仓库包含两部分：

- `comfyui-plugin/`：ComfyUI Prompt Relay 增强插件，用于 `提示词接力编码（时间轴）` 节点。
- `codex-skill/ltx-prompt-relay/`：给 Codex / agent 使用的提示词生成 skill，用来把中文创意、分镜脚本或外部 agent 文本整理成 LTX 适合的 Prompt Relay 导入格式。

## 主要能力

- 外部 agent 可通过 ComfyUI HTTP bridge 导入提示词，不依赖 ComfyUI MCP。
- 支持 Markdown 镜头脚本导入，并自动拆成全局提示词和分镜提示词。
- 导入弹窗带历史记录，打开时默认显示当前节点里已有的完整提示词。
- 按镜头时长自动写入时间轴、`local_prompts`、`segment_lengths` 和 `max_frames`。
- 对 LTX 常见 `8n+1` 帧规则做兼容，最多把 7 帧余量加到最后一个收尾镜头。
- 合成阶段会去掉草稿分隔符 `|`，最终节点字段不再带竖线。
- skill 默认英文 payload，中文只用于用户确认；真实中文对白保留中文。

## 安装 ComfyUI 插件

把 `comfyui-plugin/` 目录内容复制到：

```text
ComfyUI/custom_nodes/ComfyUI-PromptRelay
```

然后重启 ComfyUI，并刷新浏览器页面。

下面命令中的 `COMFYUI_HOST` 请替换成你的 ComfyUI 服务器地址：

```text
http://COMFYUI_HOST:8188
```

健康检查：

```bash
curl --noproxy '*' http://COMFYUI_HOST:8188/prompt-relay/health
```

返回里看到 `success: true` 表示后端 bridge 已加载。浏览器仍然需要打开目标工作流，因为时间轴节点写入发生在 ComfyUI 前端页面里。

## 安装 Codex Skill

把：

```text
codex-skill/ltx-prompt-relay
```

复制到：

```text
~/.codex/skills/ltx-prompt-relay
```

安装后，agent 可以用这个 skill 生成符合 Prompt Relay 要求的英文注入稿、中文确认稿和独立负向词。

## Skill 的核心规则

`Global Prompt` 只放全片持续存在的信息：

- 视觉风格
- 环境、时间、光线
- 人物身份锚点、服装
- 固定道具
- 画面质感
- 全片固定的音频策略

镜头运动、拍摄手法、景别、焦距、构图变化、推拉摇移、跟拍等内容，默认都放到每条 `Shot Prompt` 里。只有“全程固定镜头口播 / 固定机位直播 / 整段不动镜头”这种贯穿全片的要求，才写进全局。

推荐全局音频句：

```text
Audio: on-set synchronous sound and live dialogue only, no background music, with natural room tone matching the visible space.
```

篮球场景可以把 `room tone` 改成 `court ambience`；直播间可以改成 `livestream room tone`。

## 中文对白格式

视频里要说中文时，英文 payload 内保留真实中文台词，格式如下：

```text
Shot 2 3s, prompt: The host says warmly in Mandarin: "直播间专属福利，全部都是地板价，喜欢别错过。"
```

要求：

- 引号用英文 ASCII 双引号 `"`。
- 引号里只放角色实际说出的中文。
- 说话人、语气、语言说明用英文写在引号前。
- 不翻译用户给出的中文对白，不擅自改台词。

## 决策门

skill 生成提示词后，应先展示：

1. 中文确认稿
2. 英文注入稿
3. 独立负向词

然后只停在一个决策门：让用户选择 `继续修改` 或 `注入当前版`。

如果 agent 环境支持弹窗选择、用户输入选择或 `request_user_input`，应优先用弹窗。弹窗只给两个主选项：

- `继续修改`
- `注入当前版`

用户明确选择 `注入当前版` 后，才允许调用 HTTP bridge 或导入脚本。任何修改都会让授权失效，需要重新走一次决策门。

## HTTP Bridge 导入

推荐用 skill 内置脚本：

```bash
python3 scripts/import_prompt.py payload.md \
  --base-url http://COMFYUI_HOST:8188 \
  --timeout 30
```

也可以直接调用接口：

```bash
curl --noproxy '*' -X POST http://COMFYUI_HOST:8188/prompt-relay/import \
  -H 'Content-Type: application/json' \
  --data-binary '{"markdown":"# Global Prompt\nStyle: ...\n\n# Shot Prompts\nShot 1 2s, prompt: ..."}'
```

返回 202 只表示任务已接收。必须继续查询 `status_url`；只有状态变成 `applied` 才算真正写入节点。

常见状态：

- `queued`：浏览器页面未在线，等待领取。
- `dispatched`：已发给浏览器，但还没有写入回执。
- `applied`：已写入 Prompt Relay 时间轴节点。
- `failed`：解析或写入失败，查看错误信息。

多个 ComfyUI 浏览器页面同时在线时，先从 `/prompt-relay/health` 读取 `client_ids`，再指定目标 `client_id`，避免导错页面。

## 推荐输入格式

```text
# Global Prompt
Style: high-end e-commerce livestream video with polished commercial lighting and natural skin texture. A male host stands behind a product table with the featured products arranged clearly in front of him. Audio: on-set synchronous sound and live dialogue only, no background music, with livestream room tone matching the visible space.

# Shot Prompts
Shot 1 2.5s, prompt: He sets the toy back on the table, turns his torso toward the other products, and presents them with an open-hand gesture.
Shot 2 7s, prompt: The camera settles into a stable medium close-up. He looks into the lens and says warmly in Mandarin: "直播间专属福利，全部都是地板价，喜欢别错过。"
```

草稿里可以临时用 `|` 分隔分镜，但最终导入稿必须改成上面这种逐行 `Shot N Ns, prompt: ...`。`|` 不应进入节点的 `local_prompts` 字段。

## 注意事项

- ComfyUI MCP 不是必需项；只要 agent 能访问 ComfyUI HTTP 地址即可。
- 不要把 ComfyUI 直接暴露到公网。
- 云端 agent 通常无法直接访问 `192.168.*` 局域网地址，需要本地 relay、VPN 或安全隧道。
- 浏览器页面需要刷新到新版前端脚本，否则后端 bridge 在线也可能无法应用导入。
- 只有脚本返回 `APPLIED` 或状态查询为 `applied`，才能说“已注入”。
