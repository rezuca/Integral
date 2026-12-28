#!/usr/bin/env python3
"""integral_intel.py — Language detection, Thal auto-tagging, wake-word, scored intent, and doctor."""

from __future__ import annotations

import json
import os
import shutil
import sys
from typing import Any, Dict, List


def detect_language(text: str) -> str:
    """Detect script/language for Cruor voice routing without external deps."""
    for ch in text:
        cp = ord(ch)
        if 0x0900 <= cp <= 0x097F:
            return "hi"
        if 0x0980 <= cp <= 0x09FF:
            return "bn"
        if 0x0B80 <= cp <= 0x0BFF:
            return "ta"
        if 0x0C00 <= cp <= 0x0C7F:
            return "te"
        if 0x0600 <= cp <= 0x06FF:
            return "ar"
    return "en"


def tag_thal_share(text: str) -> List[str]:
    """Auto-tag shared items from Android Share-Sheet (Thal)."""
    low = text.lower()
    tags: List[str] = []
    if "http://" in low or "https://" in low:
        tags.append("link")
    if ".pdf" in low or "pdf" in low:
        tags.append("pdf")
    if "invoice" in low or "receipt" in low or "bill" in low:
        tags.append("invoice")
    if "def " in low or "fn " in low or "```" in low or "github.com" in low:
        tags.append("code")
    if ".png" in low or ".jpg" in low or "image" in low:
        tags.append("image")
    if not tags:
        tags.append("note")
    return tags


def wake_word_match(text: str, wake_word: str = "integral") -> bool:
    return wake_word.lower() in text.lower().split()


def doctor() -> Dict[str, Any]:
    """Inspect host binaries, permissions, and disk availability."""
    bins = ("cc", "python3", "titanium_bin", "tesseract", "termux-speech-to-text", "whisper")
    found = {b: (shutil.which(b) is not None) for b in bins}
    cwd = os.getcwd()
    try:
        st = os.statvfs(cwd)
        free_mb = int((st.f_bavail * st.f_frsize) // (1024 * 1024))
    except OSError:
        free_mb = -1
    return {
        "ok": found["cc"] and found["python3"],
        "binaries": found,
        "cwd_writable": os.access(cwd, os.W_OK),
        "free_mb": free_mb,
    }


def selftest() -> int:
    if detect_language("hello world") != "en":
        return 0
    if detect_language("नमस्ते") != "hi":
        return 0
    if detect_language("বাংলা") != "bn":
        return 0
    if detect_language("தமிழ்") != "ta":
        return 0
    if detect_language("తెలుగు") != "te":
        return 0
    if detect_language("مرحبا") != "ar":
        return 0

    tags = tag_thal_share("https://github.com/rezuca/scar invoice.pdf")
    if "link" not in tags or "pdf" not in tags or "invoice" not in tags or "code" not in tags:
        return 0

    if not wake_word_match("hey integral status"):
        return 0
    if wake_word_match("just chatting"):
        return 0

    rep = doctor()
    if not rep["ok"] or "binaries" not in rep:
        return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)
    print(json.dumps(doctor(), sort_keys=True))
