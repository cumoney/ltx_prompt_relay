---
name: ltx-prompt-relay
description: 将中文创意、分镜脚本或 agent 文本转换为适合 LTX-2/LTX-2.3 与 ComfyUI Prompt Relay 时间轴导入的英文提示词，另生成仅供用户确认的中文对照稿，并可通过 ComfyUI HTTP bridge 注入当前浏览器节点、等待 applied 回执。用于单图生视频、多事件连续镜头、提示词接力、时间轴分镜、global_prompt/local_prompts 拆分、外部 agent API 导入、LTX 提示词优化与格式校验。Trigger：LTX prompt, LTX-2 prompt, LTX-2.3, Prompt Relay, prompt relay injection, timeline prompt, 单图生视频提示词, 提示词接力, 时间轴提示词, 分镜提示词注入, 中译英视频提示词.
---

# LTX Prompt Relay

把用户意图转换为两份严格分离的内容：

1. `English injection payload`：唯一允许传给 Prompt Relay API 的文本；仅英文动作描述中用 ASCII 双引号括起的中文原台词允许中文。
2. `Chinese review copy`：只给用户核对，不得进入 API payload。

需要详细格式时读 [references/prompt-spec.md](references/prompt-spec.md)。需要调用插件 API 时读 [references/integration.md](references/integration.md)。需要解释规则来源或模型差异时读 [references/source-notes.md](references/source-notes.md)。

## 工作流程

1. 读取用户提供的图片、中文意图、角色卡、环境、固定道具、镜头顺序和时长。能从图片确认的事实优先于文字推测。
2. 识别并消解冲突。图片与文字冲突时，除非用户明确要求变化，否则保持图片中的可见外观和空间连续性。
3. 把固定信息写入 `Global Prompt`，把按时间发生的变化写入 `Shot Prompts`。镜头运动、拍摄手法、景别变化、焦距和构图变化默认属于单个镜头；除非用户明确要求全程固定镜头口播，否则不要写进全局。
4. 根据动作、对白、情绪停顿和镜头节奏计算每段时长，不先填整数再硬塞内容。中文对白可用 `python3 scripts/estimate_duration.py '台词' --pace warm --action-seconds 2` 辅助估算。
5. 先写英文注入稿，再从英文逐条生成语义等价的中文确认稿。不要先写中文后逐字翻译。
6. 运行 `python3 scripts/validate_prompt.py <english-file>`；修复所有 error，并处理有意义的 warning。
7. 默认先展示中文确认稿、英文注入稿和独立负向词，并停在一个决策门：请用户选择“继续修改”或“注入当前版”。用户选择注入当前版之前，不得注入。

## 决策门

- 生成提示词后，必须让用户先看中文版提示词、镜头顺序、时长、中文对白和分镜意图，然后只给一个选择：继续修改，或注入当前版。
- 如果当前 agent 环境提供弹窗选择、用户输入选择、`request_user_input` 或等价能力，必须优先用弹窗呈现这个决策门。弹窗只给两个主选项：`继续修改` 和 `注入当前版`；推荐默认项是 `继续修改`，避免误注入。
- 弹窗文案要说明：选择 `注入当前版` 代表用户已确认当前中文版提示词、时长、对白和分镜意图，并授权把当前英文 payload 注入 Prompt Relay。
- 如果当前 agent 没有弹窗选择能力，才退回普通文字询问，并要求用户明确回复 `继续修改` 或 `注入当前版`。
- 用户回复继续修改、提出改动、未明确选择注入当前版，或只泛泛说“看到了/可以”时，不调用 HTTP bridge、浏览器 API 或任何自动导入脚本。
- 用户明确选择“注入当前版”“按这个注入”“确认注入”等同义表达时，才运行 `scripts/import_prompt.py` 并等待 `APPLIED`。
- 即使用户一开始说“自动注入”或“生成后注入”，也仍需经过这个决策门；除非用户在同一轮明确给出“中文稿免确认并直接注入”的授权。
- 注入授权只对当前这版 payload 有效。任何镜头、时长、对白、全局提示词或负向词修改后，都要重新走一次“继续修改 / 注入当前版”的决策门。
- 对外部 agent 来说，用户未明确选择注入当前版时，`import_prompt.py`、`/prompt-relay/import` 和 `window.PromptRelayTimelineAPI.importText` 都视为禁用。

## Global Prompt 规则

- 只写全片持续存在的可见事实：视觉风格、环境、时间、光线、人物身份锚点、服装、固定道具、色彩和画面质感。
- 用户需要保留同期声、口播、现场声或未指定音乐时，全局可加入固定音频锚点：`Audio: on-set synchronous sound and live dialogue only, no background music, with natural room tone matching the visible space.`。根据场景可把 `room tone` 换成 `court ambience`、`livestream room tone` 等现场环境声。
- 不写镜头运动、拍摄手法、景别变化、焦距、构图变化、推拉摇移、跟拍、手持感、特写/中景/广角等镜头指令。这些内容放进对应 `Shot Prompt`。
- 只有用户明确要“全程固定镜头口播”“固定机位直播”“整段不动镜头”时，才可在全局写最小稳定约束，例如 `The camera stays locked on a stable tripod for the entire talk-to-camera segment.`；不要同时在全局写具体焦距或景别变化。
- 单图生视频时只保留有助于一致性的最小身份锚点，不凭空补充图片中看不到的细节。
- 不写动作序列、时间连接词、镜头切换或负向词。
- 把风格放在开头。默认 45-90 个英文词。

## Local Prompt 规则

- 每段只写该时段新增的、可观察的变化，不重复 Global Prompt。
- 按真实发生顺序写，使用现在时或现在进行时及主动动词。
- 每段优先一个主体动作，可附一个自然次级反应；复杂动作拆段。
- 用身体表现替代抽象心理标签，例如把 `sad` 改成 `her gaze lowers and her shoulders sink slightly`。
- 机位与镜头运动必须清楚，并写明相对主体的关系；用户未要求时不要凭空增加炫技运动。
- 下一段从上一段结束状态继续，禁止人物、道具、方向或姿势无解释重置。
- 多人物时反复使用明确身份或名字，避免含糊的 `he`、`she`、`they`。
- 不写时间戳、剪辑指令、`the scene opens`、不可见的气味触感或创作者意图。

## LTX 遵循性约束

- 全部英文正向文本默认不超过 200 词；宁可减少装饰词，也要保留动作顺序、主体、机位和终态。
- 使用字面、客观、可拍摄的描述。避免关键词堆叠、互相冲突的风格、复杂物理、多主体并行动作和过多物件。
- 近景写精确的面部与手部变化；远景减少微表情要求。
- 若用户要求中文对白，必须保留中文原文并放在对应动作发生的镜头内。先用英文明确说话人、可见语气和语言，再用 ASCII 双引号括起原台词，例如 `The host says warmly in Mandarin: "直播间专属福利，喜欢别错过。"`。不翻译、不润色、不擅自补台词。未要求时不要自动编对白或声音。
- LTX-2.3 支持音频描述。全片持续存在的同期声策略放全局；某个镜头里发生的具体声音，例如拍球声、脚步声、现场中文对白、物体碰撞声，写在对应镜头内。
- 正向 payload 中不放 `no`、`avoid`、`without` 形式的负向约束。负向词单独输出给标准 negative conditioning。

## 时长与节奏

- 先估算对白本身能自然说完的时间，再加入句前准备、标点停顿、句后情绪停留和镜头收稳。
- 中文口播基准：促销快讲 4.5-5.5 字/秒，自然口语 3.5-4.5 字/秒，温和或强调 3-4 字/秒，迟疑或强情绪 2-3 字/秒。
- 逗号通常留 0.2-0.35 秒，句号/问号/感叹号留 0.35-0.6 秒，省略号留 0.6-1 秒。
- 简单拿放、转头、抬手需约 0.6-1.5 秒；转身加指向等组合动作需约 1.5-3 秒；明确情绪反应通常再留 0.4-1.2 秒。
- 动作与对白同时发生时，用 `句前准备 + max(对白, 并行动作, 镜头运动) + 句后停留`，不要把三者全部相加。
- 镜头切到或收稳在目标景别通常留 0.3-0.8 秒。结尾至少留 0.3-0.7 秒可稳定停住。
- 结果向上取整到 0.5 秒。单段超过约 6-8 秒时，优先在自然语义停顿处分段；不得拆坏一句对白或压缩成不自然语速。
- 用户给定总时长不足时，明确指出冲突并建议删词、拆镜或延长，不擅自加速对白。
- 最终镜头应能自然稳定停留。增强插件检测到节点沿用 LTX `8n+1` 帧规则时，会按总时长和 FPS 向上补齐到合法帧数，并把最多 7 帧的余量加到最后一个镜头；agent 不要为这一个终止帧额外虚构镜头或增加 1 秒。

## 固定输出格式

英文注入稿除 ASCII 双引号内的中文原台词外必须是英文，且严格采用：

```text
# Global Prompt
Style: ...

# Shot Prompts
Shot 1 1.5s, prompt: ...
Shot 2 3s, prompt: She turns toward the man and says softly in Mandarin: "你终于来了。"
```

草稿里可用 `|` 临时分隔分镜，但合成最终英文注入稿时必须删除这些分隔符，并改写为逐行 `Shot N Ns, prompt: ...`。`|`、`｜` 或类似分隔符不得进入 `Global Prompt`、单条 `Shot Prompt` 或节点的 `local_prompts` 字段。

不要把 Markdown 围栏、中文说明、中文确认稿或负向词传入 API。中文只能作为实际要在视频中说出的原台词出现在 ASCII 双引号内。

中文确认稿按相同镜头编号和时长逐条对应，允许自然中文，但不得被拼接到英文稿中。最后另列 `Negative prompt (separate)`，默认可从 `worst quality, inconsistent motion, blurry, jittery, distorted, flicker` 起步，只增加与当前失败风险直接相关的词。

## 注入

只有用户在决策门明确选择注入当前版后，才允许注入。允许注入时，优先使用不依赖浏览器自动化权限的 HTTP bridge：

```bash
python3 scripts/import_prompt.py payload.md \
  --base-url http://COMFYUI_HOST:8188 \
  --timeout 30
```

指定节点时加 `--node-id 123`。多个 ComfyUI 浏览器页面同时连接时，先读 bridge health 返回的 `client_ids`，再加 `--client-id ...`。完整协议见 [references/integration.md](references/integration.md)。

这条路径不要求用户安装 ComfyUI MCP。只需要增强插件后端已随 ComfyUI 启动、agent 能访问其 HTTP 地址，并且浏览器打开了包含目标时间轴节点的工作流。MCP 可以调用同一接口，但不是依赖项。

只在 agent 确实拥有当前 ComfyUI 页面的 JavaScript 执行通道时，才把 `window.PromptRelayTimelineAPI.importText(...)` 作为备用路径。

注入后核对：

- `global_prompt` 只有英文固定信息。
- 时间轴镜头数、编号顺序和时长一致。
- `local_prompts` 只有英文动作变化。
- 除 ASCII 双引号内的实际中文台词外，中文确认稿和负向词未进入节点。

只有 `import_prompt.py` 退出码为 0 且输出 `APPLIED`，或页面内调用返回并已核对节点字段时，才能声称“已注入”。`queued`、`dispatched`、HTTP 202、服务在线、扩展 JS 可访问或超时都不代表已注入。

出现 `queued/dispatched` 超时时，报告“任务已提交但未应用”，提示用户保持 ComfyUI 页面打开并加载目标时间轴节点。bridge 不存在时说明插件后端尚未加载，通常需要重启 ComfyUI；不要误报 ComfyUI 未运行。

不要仅凭某个名为 `agent-browser` 的 skill 不存在，就断言没有浏览器自动化能力。需要备用浏览器路径时，先检查当前会话实际暴露的 Browser、Chrome、Computer Use、DevTools 或等价工具；只有工具发现和连接都失败后才能报告不可用。

## 不完整输入

仅缺次要信息时做最保守假设并标注在中文确认稿中。缺少会改变主体、镜头顺序、总时长或关键动作的信息时，先问一个最关键的问题。不要为了填满模板而发明人物、道具、相机运动或剧情。
