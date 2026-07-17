# Source notes

检索日期：2026-07-17。

## Prompt Relay 作者项目

- 项目主页：https://github.com/GordonChen19/Prompt-Relay
- 作者实现把 `global_prompt` 用作贯穿视频的人物、物体和场景锚点，把有序 `local_prompts` 分配到指定时间段。
- 论文项目的公开实现主要以 Wan 2.2 为例。把提示词写法用于 LTX 是本地 ComfyUI 插件适配后的工程组合，不应表述为作者仓库官方验证了 LTX。

## LTX 官方提示词规则

- LTX-2 README：https://github.com/Lightricks/LTX-2#%EF%B8%8F-prompting-for-ltx-2
- 官方提示指南：https://ltx.io/blog/prompting-guide-for-ltx-2
- 官方 ComfyUI enhancer 示例：https://github.com/Lightricks/ComfyUI-LTXVideo/blob/master/example_workflows/2.0/LTX-2_I2V_Distilled_wLora.json

可复用结论：

- 按时间顺序写动作，使用字面、精确、连续的描述。
- 包含主体动作、外观、环境、机位运动、光线和颜色，但总提示词保持在 200 词以内。
- 使用现在时；4-8 个描述句通常足以覆盖一个完整片段。
- 机位运动要写清与主体的关系；未请求时不要由增强器凭空发明。
- 图生视频只描述相对输入图发生的变化，错误重述首帧细节可能诱发跳切。
- 用可见姿态和表情表达情绪，不依赖不可见的内心标签。
- 避免可读文字/logo、复杂或混乱物理、过多人物与动作、冲突光源和过度复杂的提示词。
- 官方基础负向词示例包括 `worst quality, inconsistent motion, blurry, jittery, distorted`。

## 本 skill 的工程推导

Prompt Relay 会把 global 和所有 local 文本拼成完整 conditioning，再用时间路由限制每个 local 的主要作用区间。由此推导：

- 英文总词数预算应用于 global 与所有 local 的合计，而不是每段各 200 词。
- 固定描述不应在每个 local 重复。
- 中文确认稿必须完全离开 API payload，否则会进入 global conditioning；实际中文对白是例外，必须只放在对应 local prompt 的 ASCII 双引号内，并由英文注明说话人与 `in Mandarin`。
- 负向约束应走独立 negative conditioning，而不是塞入正向 global。
