#!/usr/bin/env python3
"""Estimate a practical Prompt Relay segment duration for Chinese dialogue."""

from __future__ import annotations

import argparse
import math
import re


PACE_RATES = {
    "promo": 5.0,
    "natural": 4.0,
    "warm": 3.8,
    "emotional": 2.6,
    "hesitant": 2.2,
}
HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
PAUSES = {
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


def ceil_half(value: float) -> float:
    return math.ceil(value * 2) / 2


def estimate(
    dialogue: str,
    rate: float,
    action_seconds: float,
    camera_seconds: float,
    lead_in: float,
    tail_hold: float,
) -> dict[str, float | int]:
    characters = len(HAN_RE.findall(dialogue))
    punctuation_pause = sum(PAUSES.get(char, 0.0) for char in dialogue)
    spoken_seconds = characters / rate if characters else 0.0
    dialogue_seconds = spoken_seconds + punctuation_pause
    concurrent_seconds = max(dialogue_seconds, action_seconds, camera_seconds)
    raw_total = lead_in + concurrent_seconds + tail_hold
    return {
        "characters": characters,
        "spoken_seconds": spoken_seconds,
        "punctuation_pause": punctuation_pause,
        "dialogue_seconds": dialogue_seconds,
        "raw_total": raw_total,
        "recommended_seconds": ceil_half(raw_total),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dialogue", help="Chinese dialogue without surrounding quotes")
    parser.add_argument("--pace", choices=PACE_RATES, default="natural")
    parser.add_argument("--chars-per-second", type=float)
    parser.add_argument("--action-seconds", type=float, default=0.0)
    parser.add_argument("--camera-seconds", type=float, default=0.0)
    parser.add_argument("--lead-in", type=float, default=0.4)
    parser.add_argument("--tail-hold", type=float, default=0.5)
    args = parser.parse_args()

    rate = args.chars_per_second or PACE_RATES[args.pace]
    values = [rate, args.action_seconds, args.camera_seconds, args.lead_in, args.tail_hold]
    if rate <= 0 or any(value < 0 for value in values[1:]):
        parser.error("rate must be positive and time values cannot be negative")

    result = estimate(
        args.dialogue,
        rate,
        args.action_seconds,
        args.camera_seconds,
        args.lead_in,
        args.tail_hold,
    )
    print(f"pace: {args.pace} ({rate:g} Chinese characters/second)")
    print(f"spoken Chinese characters: {result['characters']}")
    print(f"dialogue with punctuation: {result['dialogue_seconds']:.2f}s")
    print(f"combined before rounding: {result['raw_total']:.2f}s")
    print(f"recommended segment: {result['recommended_seconds']:.1f}s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
