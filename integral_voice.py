#!/usr/bin/env python3
"""integral_voice.py — Fast offline multilingual voice-intent router for Integral (∫).

Zero-latency deterministic fast path before waking any LLM (matches Cruor's
core trained languages: English, Hindi, Bengali, Tamil, Telugu, Arabic):
  - Instant hardware/software E-STOP recognition in all 6 languages
  - Mode switching (explorer / balanced / monk), HUD, status, and pause intents
"""

from __future__ import annotations

import json
import sys
from typing import Dict, List

ESTOP_KEYWORDS = (
    # English
    "stop", "halt", "emergency stop", "e-stop", "estop", "freeze",
    # Hindi
    "रुको", "रुक जाओ", "बंद करो",
    # Bengali
    "থামো", "থাম", "বন্ধ করো",
    # Tamil
    "நில்", "நிறுத்து",
    # Telugu
    "ఆగు", "ఆపండి",
    # Arabic
    "توقف", "قف",
)

INTENT_RULES = (
    ("estop", ESTOP_KEYWORDS),
    ("hud", ("show hud", "open hud", "dashboard", "status screen", "হুড")),
    ("dream", ("dream cycle", "consolidate", "sleep mode", "night digest")),
    ("mode_monk", ("monk mode", "quiet mode", "focus mode", "strict mode")),
    ("mode_explorer", ("explorer mode", "open mode")),
    ("mode_balanced", ("balanced mode", "normal mode")),
)


def classify_voice(utterance: str) -> Dict[str, object]:
    """Classify a voice transcript with zero LLM latency."""
    cleaned = str(utterance).strip().lower()
    if not cleaned:
        return {"ok": False, "intent": "empty", "fast_path": False}

    for intent, words in INTENT_RULES:
        for kw in words:
            if kw in cleaned:
                return {
                    "ok": True,
                    "intent": intent,
                    "fast_path": True,
                    "matched": kw,
                    "priority": "critical" if intent == "estop" else "normal",
                }

    return {"ok": True, "intent": "delegate_llm", "fast_path": False, "priority": "normal"}


def selftest() -> int:
    # Instant E-stop across all 6 languages
    for phrase in ("emergency stop now!", "रुको", "থামো", "நில்", "ఆగు", "توقف"):
        r = classify_voice(phrase)
        if not r["ok"] or r["intent"] != "estop" or r["priority"] != "critical":
            return 0
    if classify_voice("switch to monk mode")["intent"] != "mode_monk":
        return 0
    if classify_voice("explain calculus to me")["intent"] != "delegate_llm":
        return 0
    if classify_voice("   ")["ok"]:
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    text = " ".join(argv[1:]).strip()
    print(json.dumps(classify_voice(text), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
