#!/usr/bin/env python3
"""Validate an English Prompt Relay import document."""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path


GLOBAL_HEADER = "# Global Prompt"
SHOTS_HEADER = "# Shot Prompts"
SHOT_RE = re.compile(
    r"^Shot\s+(?P<number>\d+)\s+(?P<seconds>\d+(?:\.\d+)?)s,\s*prompt:\s*(?P<prompt>.+)$"
)
WORD_RE = re.compile(r"[A-Za-z0-9]+(?:['-][A-Za-z0-9]+)*")
NEGATIVE_IN_POSITIVE = re.compile(r"\b(?:no|not|avoid|without)\b", re.IGNORECASE)
ALLOWED_AUDIO_NEGATION = re.compile(
    r"\bno\s+(?:background\s+music|music|musical\s+score|soundtrack|added\s+music)\b",
    re.IGNORECASE,
)
CUT_LANGUAGE = re.compile(r"\b(?:cut to|scene change|scene changes|transition to)\b", re.IGNORECASE)
CHINESE_DIALOGUE = re.compile(r'"[^"\n]*[\u3400-\u4dbf\u4e00-\u9fff][^"\n]*"')
NON_ASCII = re.compile(r"[^\x00-\x7f]")
HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
DIALOGUE_PAUSES = {
    "，": 0.25,
    ",": 0.25,
    "；": 0.35,
    ";": 0.35,
    "。": 0.45,
    ".": 0.45,
    "！": 0.5,
    "!": 0.5,
    "？": 0.5,
    "?": 0.5,
    "…": 0.7,
}


def word_count(text: str) -> int:
    return len(WORD_RE.findall(text))


def minimum_dialogue_segment_seconds(dialogue: str) -> float:
    characters = len(HAN_RE.findall(dialogue))
    pauses = sum(DIALOGUE_PAUSES.get(char, 0.0) for char in dialogue)
    raw = 0.4 + characters / 4.0 + pauses + 0.5
    return math.ceil(raw * 2) / 2


def validate(text: str, max_words: int) -> tuple[list[str], list[str], int, int]:
    errors: list[str] = []
    warnings: list[str] = []
    normalized = text.replace("\r\n", "\n").replace("\r", "\n").strip()

    dialogue_spans = CHINESE_DIALOGUE.findall(normalized)
    ascii_candidate = CHINESE_DIALOGUE.sub("CHINESE_DIALOGUE", normalized)
    if NON_ASCII.search(ascii_candidate):
        errors.append(
            'non-English text is allowed only as Chinese dialogue inside ASCII quotes: "中文原台词"'
        )

    lines = [line.strip() for line in normalized.splitlines() if line.strip()]
    if not lines or lines[0] != GLOBAL_HEADER:
        errors.append(f"first non-empty line must be exactly: {GLOBAL_HEADER}")

    if SHOTS_HEADER not in lines:
        errors.append(f"missing section header: {SHOTS_HEADER}")
        return errors, warnings, 0, word_count(normalized)

    shot_header_index = lines.index(SHOTS_HEADER)
    global_lines = lines[1:shot_header_index]
    if not global_lines:
        errors.append("Global Prompt is empty")
    global_prompt = " ".join(global_lines)
    if CHINESE_DIALOGUE.search(global_prompt):
        errors.append("Chinese dialogue is allowed only inside a Shot prompt, not Global Prompt")

    shot_lines = lines[shot_header_index + 1 :]
    if not shot_lines:
        errors.append("Shot Prompts is empty")

    prompts: list[str] = []
    durations: list[float] = []
    numbers: list[int] = []
    for line_no, line in enumerate(shot_lines, start=shot_header_index + 2):
        match = SHOT_RE.fullmatch(line)
        if not match:
            errors.append(
                f"line {line_no} must match: Shot 1 1.5s, prompt: English motion"
            )
            continue
        number = int(match.group("number"))
        seconds = float(match.group("seconds"))
        prompt = match.group("prompt").strip()
        numbers.append(number)
        durations.append(seconds)
        prompts.append(prompt)
        if seconds <= 0:
            errors.append(f"Shot {number} duration must be greater than zero")
        if "|" in prompt or "｜" in prompt:
            errors.append(f"Shot {number} contains a pipe separator; remove it from the final prompt")
        if word_count(prompt) > 40:
            warnings.append(f"Shot {number} has more than 40 words; consider splitting it")
        if CHINESE_DIALOGUE.search(prompt) and not re.search(r"\bin Mandarin\b", prompt, re.IGNORECASE):
            warnings.append(f"Shot {number} has Chinese dialogue but does not specify 'in Mandarin'")
        for dialogue_span in CHINESE_DIALOGUE.findall(prompt):
            minimum = minimum_dialogue_segment_seconds(dialogue_span[1:-1])
            if seconds < minimum:
                warnings.append(
                    f"Shot {number} is {seconds:g}s but its Chinese dialogue needs about "
                    f"{minimum:g}s at a natural baseline"
                )

    expected = list(range(1, len(numbers) + 1))
    if numbers and numbers != expected:
        errors.append(f"shot numbers must be contiguous from 1; found {numbers}")

    positive_text = " ".join([global_prompt, *prompts]).strip()
    total_words = word_count(positive_text)
    if total_words > max_words:
        errors.append(f"positive prompt has {total_words} words; maximum is {max_words}")
    if word_count(global_prompt) > 90:
        warnings.append("Global Prompt has more than 90 words; keep only persistent anchors")
    negation_check_text = ALLOWED_AUDIO_NEGATION.sub("ALLOWED_AUDIO_RULE", positive_text)
    if NEGATIVE_IN_POSITIVE.search(negation_check_text):
        warnings.append("positive payload contains no/not/avoid/without; move negative constraints out")
    if CUT_LANGUAGE.search(positive_text):
        warnings.append("payload contains cut/transition language; Prompt Relay works best as continuity")

    return errors, warnings, len(prompts), total_words


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("path", type=Path, help="English Prompt Relay Markdown file")
    parser.add_argument("--max-words", type=int, default=200)
    args = parser.parse_args()

    if args.max_words <= 0:
        parser.error("--max-words must be greater than zero")
    try:
        text = args.path.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    errors, warnings, shots, words = validate(text, args.max_words)
    for message in errors:
        print(f"ERROR: {message}")
    for message in warnings:
        print(f"WARNING: {message}")
    if errors:
        print(f"FAIL: {len(errors)} error(s), {len(warnings)} warning(s)")
        return 1
    print(f"OK: {shots} shot(s), {words} positive words, {len(warnings)} warning(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
