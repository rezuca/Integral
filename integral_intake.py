#!/usr/bin/env python3
"""integral_intake.py — Zero-dependency intent classifier & Scar risk gate for Integral Intelligence (∫).

Turns raw text or Thal/CLI events into the structured flags consumed by
integral_adapter.plan_event(), automatically assigning a conservative Scar
decision ('allow', 'confirm', or 'deny') before Kerykon can ever run.
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List, Tuple

import integral_adapter

VOICE_TERMS = (
    "speak", "say", "voice", "read aloud", "aloud", "audio", "tts", "cruor",
    "pronounce", "listen", "talk",
)
IMAGE_TERMS = (
    "image", "draw", "picture", "photo", "logo", "cover", "poster", "render",
    "illustrate", "edit image", "upscale", "eikon", "wallpaper", "icon",
)
ACTION_TERMS = (
    "send", "sms", "text ", "call ", "email", "mail", "run ", "exec", "shell",
    "delete", "remove", "rm ", "wipe", "install", "open ", "notify", "alarm",
    "toggle", "wifi", "sms", "kerykon", "webhook", "post ",
)
MEMORY_TERMS = (
    "remember", "recall", "last time", "earlier", "note", "save", "saved",
    "forgot", "history", "my ", "mneme", "know about", "who is",
)

# Hard subtractive deny patterns (never execute autonomously).
DENY_TERMS = (
    "rm -rf", "format ", "wipe phone", "factory reset", "sudo rm",
    "mkfs", "dd if=", "shutdown", "reboot",
)

# Actions that require explicit user confirmation before Kerykon runs.
CONFIRM_TERMS = (
    "send", "sms", "text ", "call ", "email", "mail", "delete", "remove",
    "rm ", "install", "webhook", "post ", "run ", "exec", "shell",
)


def _has_any(text_l: str, terms: Tuple[str, ...]) -> bool:
    return any(term in text_l for term in terms)


def classify_event(text: str, source: str = "cli") -> Dict[str, Any]:
    """Extract organ need-flags and a conservative Scar decision from raw text."""
    text_l = f" {text.strip().lower()} "

    need_voice = _has_any(text_l, VOICE_TERMS)
    need_image = _has_any(text_l, IMAGE_TERMS)
    need_action = _has_any(text_l, ACTION_TERMS)
    need_mem = _has_any(text_l, MEMORY_TERMS) or source in ("thal", "sensor")
    # Default to reasoning whenever text is non-empty and not a pure single-organ ping.
    need_reason = bool(text.strip())

    scar_decision = "deny"
    if _has_any(text_l, DENY_TERMS):
        scar_decision = "deny"
    elif need_action:
        if _has_any(text_l, CONFIRM_TERMS):
            scar_decision = "confirm"
        else:
            scar_decision = "allow"
    else:
        scar_decision = "allow"

    return {
        "source": source,
        "text": text,
        "need_reason": need_reason,
        "need_voice": need_voice,
        "need_image": need_image,
        "need_action": need_action,
        "need_mem": need_mem,
        "scar_decision": scar_decision,
    }


def run_event(
    text: str,
    source: str = "cli",
    *,
    available: Dict[str, bool] | None = None,
    max_active: int = 2,
    handlers: Dict[str, integral_adapter.Handler] | None = None,
    bridge_bin: str = integral_adapter.DEFAULT_BRIDGE,
) -> Dict[str, Any]:
    """Full Integral Loop: intake -> Titanium/C11 plan -> Scar gate -> dispatch."""
    intent = classify_event(text, source=source)
    plan = integral_adapter.plan_event(
        intent["source"],
        need_reason=intent["need_reason"],
        need_voice=intent["need_voice"],
        need_image=intent["need_image"],
        need_action=intent["need_action"],
        need_mem=intent["need_mem"],
        available=available,
        scar_decision=intent["scar_decision"],
        max_active=max_active,
        bridge_bin=bridge_bin,
    )
    active_handlers = handlers or {
        "mneme": lambda p: "recall:ok",
        "zeux": lambda p: "reason:ok",
        "cruor": lambda p: "voice:ok",
        "eikon": lambda p: "image:ok",
        "kerykon": lambda p: "action:ok",
    }
    return integral_adapter.dispatch_plan(plan, intent, active_handlers)


def selftest() -> int:
    # 1. Destructive command must be hard-denied by Scar.
    r1 = run_event("run rm -rf everything", source="cli")
    if r1["scar_decision"] != "deny":
        return 0
    if "kerykon" in r1["executed"] or "kerykon" in r1["held"]:
        return 0

    # 2. External message must be held for confirmation.
    r2 = run_event("remember my note and send an email", source="thal")
    if r2["scar_decision"] != "confirm":
        return 0
    if "kerykon" not in r2["held"]:
        return 0
    if "mneme" not in r2["executed"] or "zeux" not in r2["executed"]:
        return 0

    # 3. Voice + image + reasoning with max_active=2 sheds the 3rd heavy organ.
    r3 = run_event("draw a logo and read aloud my design", source="cli", max_active=2)
    if "zeux" not in r3["executed"] or "cruor" not in r3["executed"]:
        return 0
    if "eikon" not in r3["skipped"]:
        return 0

    # 4. Safe read-only prompt executes cleanly with zero held organs.
    r4 = run_event("explain how integrals work", source="cli")
    if r4["held"] != []:
        return 0
    if "zeux" not in r4["executed"]:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) == 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1

    text = " ".join(argv[1:]).strip() if len(argv) > 1 else "hello"
    result = run_event(text, source="cli")
    print(json.dumps(result, separators=(",", ":"), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
