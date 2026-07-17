# Prompt specification

## 目标结构

Prompt Relay 把完整正向 conditioning 组装为：

```text
global_prompt + local_prompt_1 + local_prompt_2 + ...
```

`global_prompt` 贯穿全片；每个 `local_prompt` 只在自己的时间段获得主要注意力。因此，固定事实放全局，时间变化放局部。重复固定信息会浪费词数，并让局部段落与全局锚点竞争。

镜头运动、拍摄手法、景别变化、焦距、构图变化、推拉摇移、跟拍和手持感默认是时间段内发生的局部信息，必须写入对应 `local_prompt`。只有全程固定镜头口播、固定机位直播或整段不动镜头这类贯穿全片的要求，才允许用一句最小约束放进 `global_prompt`。

全片持续存在的同期声策略可以写入 `global_prompt`。推荐模板：`Audio: on-set synchronous sound and live dialogue only, no background music, with natural room tone matching the visible space.`。体育场景可改为 `court ambience`，直播间可改为 `livestream room tone`。

## 英文注入稿

```text
# Global Prompt
Style: grounded cinematic realism. A compact apartment kitchen at dawn is lit by cool window light and one warm pendant lamp. A woman in her early thirties wears a dark green cardigan. A chipped white mug remains beside the sink. Audio: on-set synchronous sound and live dialogue only, no background music, with natural room tone matching the visible space.

# Shot Prompts
Shot 1 1.5s, prompt: The woman holds still beside the counter, then lowers her gaze toward the mug.
Shot 2 3.5s, prompt: Her right hand reaches for the mug and pauses just before touching the handle; she whispers in Mandarin: "你还是没有回来。"
Shot 3 1.5s, prompt: She withdraws her hand, exhales softly, and looks toward the window while the camera holds steady.
```

这段是 API payload。标题会由当前导入解析器过滤，`Shot N Ns, prompt:` 用于提取编号、秒数和局部提示词。除 ASCII 双引号中的真实中文台词外，其余内容保持英文。

## 中文对白

中文对白必须保留在英文注入稿的对应镜头中，格式固定为：

```text
Shot 2 2s, prompt: She looks directly at him and says quietly in Mandarin: "我一直在等你。"
```

- 使用 ASCII 双引号 `"`，不要使用中文弯引号。
- 引号内只放角色实际说出的中文，不放语气、动作、说话人说明或翻译。
- 说话人、音量、可见语气、同步动作和 `in Mandarin` 仍用英文写在引号前。
- 不翻译用户提供的中文台词，不修辞改写；发现明显错字时先在中文确认稿中提示。
- 一段有多句时仍放在同一对引号内；多人对白优先拆成不同时间段，避免归属不清。
- 用户未提供台词时不要自动编写对白。

## 中文确认稿

中文稿不得与英文稿拼成一个导入文档：

```text
全局：写实电影风格；黎明的小公寓厨房……
镜头1（1.5秒）：女人站在台面旁不动，随后低头看向杯子。
镜头2（3.5秒）：她右手伸向杯子，在碰到杯柄前停住，并轻声说出中文对白。
镜头3（1.5秒）：她收回手，轻轻呼气，看向窗外；镜头保持静止。
```

## 从中文意图到可见动作

| 中文意图 | 不推荐 | 推荐英文动作 |
|---|---|---|
| 她很悲伤 | She is very sad. | Her gaze drops and her shoulders sink slightly. |
| 他犹豫了 | He hesitates. | His hand stops above the handle, then slowly pulls back. |
| 气氛紧张 | The mood is tense. | He holds his breath, keeps his jaw tight, and glances toward the closed door. |
| 她突然意识到真相 | She realizes the truth. | Her eyes widen slightly; she freezes and looks down at the open letter. |

## 分段策略

- 一个局部段落承载一个主要事件。
- 动作有明确先后时，用 `then`、`as`、`while`，但不要把三四个事件压成一句。
- 需要明显状态交接时，在下一段开头接住上一段的终态，不重复人物全貌。
- 每段建议 12-40 个英文词；全局建议 45-90 词；总正向文本默认不超过 200 词。
- 用户给的时长必须先通过节奏检查，不够说完对白或完成动作时要指出冲突。未给时长时按下方公式估算；不确定总时长且会改变结构时先询问。

## 时长计算

按以下顺序计算每段，不凭感觉填秒数：

```text
对白时间 = 有声汉字数 / 对应语速 + 标点停顿
段落时间 = 句前准备 + max(对白时间, 并行动作时间, 镜头运动时间) + 句后停留
最终时长 = 向上取整到 0.5 秒
```

参考语速：

| 表演节奏 | 中文语速 |
|---|---:|
| 促销快讲、紧凑口播 | 4.5-5.5 字/秒 |
| 自然口语 | 3.5-4.5 字/秒 |
| 温和、强调、认真说明 | 3-4 字/秒 |
| 迟疑、哽咽、强情绪 | 2-3 字/秒 |

参考附加时间：逗号 0.2-0.35 秒；句末 0.35-0.6 秒；省略号 0.6-1 秒；简单动作 0.6-1.5 秒；组合动作 1.5-3 秒；句后情绪停留 0.4-1.2 秒；镜头收稳 0.3-0.8 秒。

动作和对白如果同时发生，取较长者；如果动作必须先完成再开口，则顺序相加。长对白超过一个自然镜头承载范围时，在逗号或完整分句处拆段，并保持原文顺序。

## 电商直播复合动作示例

不要把道具动作、转身、指向、镜头结尾和长对白全部挤进一个局部段落。可改为：

```text
# Global Prompt
Style: high-end e-commerce livestream video with polished commercial lighting and natural skin texture. A male host stands behind a product table with the featured products arranged clearly in front of him. His body movement stays natural and coordinated.

# Shot Prompts
Shot 1 2.5s, prompt: He sets the toy back on the table, turns his torso toward the other products, and presents them with an open-hand gesture.
Shot 2 7s, prompt: The camera settles into a stable medium close-up without shaking. He looks into the lens and says warmly in Mandarin: "直播间专属福利，全部都是地板价，喜欢别错过。"
```

这样让第一段完成物体与身体运动，第二段把注意力留给面向镜头的中文对白。这句约 19 个有声汉字，温和口播加两处逗号停顿、镜头收稳和结尾停留，约需 6.5-7 秒。`high-end e-commerce live video texture` 属于全局风格；`stable shooting` 只有在全程固定口播时才放全局。`medium close-up`、推近、平移、焦距和具体拍摄手法应写在发生它们的单个镜头内。

## 单图生视频

- 输入图已经建立人物、构图和空间。不要在局部段落重新描述整张图。
- 全局只写稳定锚点和画面连续性，不添加无法从图中确认的材质、年龄、品牌或背景物件。
- 首段直接描述第一项变化，不再安排一个“静态建立镜头”，除非用户明确要停留。
- 变化必须能从输入首帧自然开始；避免无过渡换装、转场、瞬移和机位跳变。

## 负向词

负向词属于标准 negative conditioning，不属于 Prompt Relay 正向 payload。以最短通用集合开始：

```text
worst quality, inconsistent motion, blurry, jittery, distorted, flicker
```

按实际风险增加，例如人物一致性问题增加 `identity drift, face morphing`，肢体问题增加 `extra fingers, fused hands`。不要堆与当前画面无关的负向词。


## 最终检查

- 除 ASCII 双引号内的中文原台词外，payload 是否都是英文。
- Global 是否只有固定可见事实；是否误放了镜头运动、拍摄手法、景别变化、焦距或构图变化。
- 每个 Shot 是否只写变化，且按时间顺序。
- 动作、人物、道具和视线方向是否跨段连续。
- 是否存在抽象情绪、复杂物理、冲突光源、文字 logo 或过多主体。
- 每个 Shot 内的机位、镜头运动和景别是否服务于该段事件；未请求时是否避免自创运动。
- 总词数是否不超过 200。
- 中文确认稿和负向词是否与 API payload 分离，中文对白是否仅出现在 ASCII 双引号内。
