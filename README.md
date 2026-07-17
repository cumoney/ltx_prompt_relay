# LTX Prompt Relay

[中文说明](README.zh-CN.md)

This repository contains two companion pieces for an LTX / ComfyUI Prompt Relay workflow:

- `comfyui-plugin/`: enhanced ComfyUI Prompt Relay custom node plugin with an HTTP bridge for external agent imports, import history, Markdown parsing, and timeline frame normalization.
- `codex-skill/ltx-prompt-relay/`: Codex skill for generating LTX-friendly Prompt Relay payloads from Chinese briefs or shot scripts.

## ComfyUI Plugin

Install by copying the plugin directory into ComfyUI custom nodes:

```text
ComfyUI/custom_nodes/ComfyUI-PromptRelay
```

Use the contents of `comfyui-plugin/` as that plugin directory, then restart ComfyUI and refresh the browser page.

Health check:

```bash
curl --noproxy '*' http://COMFYUI_HOST:8188/prompt-relay/health
```

The HTTP bridge accepts external imports through `/prompt-relay/import` and waits for the browser timeline editor to acknowledge `applied`.

## Codex Skill

Install by copying:

```text
codex-skill/ltx-prompt-relay
```

to:

```text
~/.codex/skills/ltx-prompt-relay
```

The skill generates:

- a Chinese review copy for user confirmation
- an English Prompt Relay payload
- a separate negative prompt

It keeps camera movement and lens choices inside per-shot prompts, keeps persistent environment and character anchors in the global prompt, removes draft `|` separators before injection, and can use the ComfyUI HTTP bridge after the user chooses `注入当前版`.
