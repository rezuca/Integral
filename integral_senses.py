#!/usr/bin/env python3
"""integral_senses.py — Ears & eyes intake layer for Integral Intelligence (∫).

Auto-detects lightweight local STT (whisper / termux-speech-to-text) and OCR
(tesseract) tools, converting audio or image inputs into normalized text events.
Gracefully degrades with zero crashes when binaries are absent.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from typing import Any, Dict


def probe_senses() -> Dict[str, bool]:
    """Check which local sensory intake binaries are available on this host."""
    return {
        "stt_termux": shutil.which("termux-speech-to-text") is not None,
        "stt_whisper": shutil.which("whisper") is not None,
        "ocr_tesseract": shutil.which("tesseract") is not None,
    }


def listen_termux(timeout: int = 15) -> Dict[str, Any]:
    """Capture spoken text via Termux:API if installed."""
    exe = shutil.which("termux-speech-to-text")
    if not exe:
        return {"ok": False, "source": "voice", "text": "", "reason": "termux-speech-to-text not found"}
    try:
        proc = subprocess.run([exe], check=False, capture_output=True, text=True, timeout=timeout)
        return {
            "ok": proc.returncode == 0,
            "source": "voice",
            "text": proc.stdout.strip(),
            "error": proc.stderr.strip(),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "source": "voice", "text": "", "reason": str(exc)}


def read_image_ocr(image_path: str, timeout: int = 20) -> Dict[str, Any]:
    """Extract text from a screenshot/image using tesseract if installed."""
    if not os.path.isfile(image_path):
        return {"ok": False, "source": "vision", "text": "", "reason": "image file not found"}
    exe = shutil.which("tesseract")
    if not exe:
        return {"ok": False, "source": "vision", "text": "", "reason": "tesseract not found"}
    try:
        proc = subprocess.run(
            [exe, image_path, "stdout"],
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        return {
            "ok": proc.returncode == 0,
            "source": "vision",
            "text": proc.stdout.strip(),
            "error": proc.stderr.strip(),
        }
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"ok": False, "source": "vision", "text": "", "reason": str(exc)}


def normalize_input(text: str = "", image_path: str | None = None, voice: bool = False) -> Dict[str, Any]:
    """Normalize text, voice, or image into one intake envelope."""
    if voice:
        return listen_termux()
    if image_path:
        return read_image_ocr(image_path)
    return {"ok": bool(text.strip()), "source": "cli", "text": text.strip()}


def selftest() -> int:
    senses = probe_senses()
    if set(senses.keys()) != {"stt_termux", "stt_whisper", "ocr_tesseract"}:
        return 0

    norm = normalize_input(text="  hello integral  ")
    if not norm["ok"] or norm["source"] != "cli" or norm["text"] != "hello integral":
        return 0

    missing_img = read_image_ocr("__does_not_exist__.png")
    if missing_img["ok"] is not False:
        return 0

    return 1


if __name__ == "__main__":
    import json
    import sys

    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(probe_senses(), sort_keys=True))
