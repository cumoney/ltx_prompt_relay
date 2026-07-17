# Prompt injection

This reference is only for submitting the current generated prompt. Do not describe or depend on how the ComfyUI plugin parses, splits, stores, or applies the prompt internally.

## Decision gate

Before submitting anything, the user must have seen the Chinese review copy and clearly chosen `注入当前版`.

If the user asks for changes, gives partial approval, or does not clearly choose injection, keep revising or wait. Any change to the prompt invalidates the previous injection choice.

## Command

Use the bundled script:

```bash
python3 scripts/import_prompt.py payload.md \
  --base-url http://COMFYUI_HOST:8188 \
  --timeout 30
```

Optional targeting:

```bash
python3 scripts/import_prompt.py payload.md \
  --base-url http://COMFYUI_HOST:8188 \
  --node-id 123 \
  --client-id CLIENT_ID \
  --timeout 30
```

`COMFYUI_HOST` is a placeholder. Use the user's actual ComfyUI host only in their local environment, not in public docs or shared examples.

## Success rule

Only report success when the script exits with code 0 and prints `APPLIED`.

If the script reports `queued`, `dispatched`, HTTP 202, a timeout, or any nonzero exit, say the prompt was submitted but not applied, or failed with the shown error. Do not claim injection succeeded.

## Scope

The skill's job is:

- generate the English prompt payload
- generate the Chinese review copy
- generate the separate negative prompt
- validate the prompt text
- submit the current prompt after the user chooses injection

The skill should not explain plugin internals such as field synchronization, parser behavior, browser event handling, or timeline storage.
