#!/usr/bin/env python3
"""integral_verify.py — SHA-256 integrity manifest generator & verifier for long-term archival."""

from __future__ import annotations

import hashlib
import json
import os
import sys
from typing import Dict, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MANIFEST_NAME = "MANIFEST.sha256"
IGNORE_FILES = {MANIFEST_NAME, "integral_bridge", "integral_mcu_firmware", "integral_fusion_test", "integral_can_test", "integral_mcu_node", "integral_profile_test", "integral_quad_test", "integral_stepper_test",
    "integral_watchdog_test",
    "integral_pid_test",
    "integral_actuator_test",
    "integral_diffdrive_test",
    "integral_rover_node"}


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def collect_files(root: str = BASE_DIR) -> List[str]:
    out: List[str] = []
    for cur, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in ("__pycache__", ".git"))
        for fname in sorted(files):
            if fname in IGNORE_FILES or fname.endswith(".pyc") or fname.endswith(".tmp"):
                continue
            rel = os.path.relpath(os.path.join(cur, fname), root)
            out.append(rel)
    return sorted(out)


def write_manifest(root: str = BASE_DIR) -> Dict[str, str]:
    entries: Dict[str, str] = {}
    lines: List[str] = []
    for rel in collect_files(root):
        digest = sha256_file(os.path.join(root, rel))
        entries[rel] = digest
        lines.append(f"{digest}  {rel}")
    manifest_path = os.path.join(root, MANIFEST_NAME)
    with open(manifest_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")
    return entries


def verify_manifest(root: str = BASE_DIR) -> Dict[str, object]:
    manifest_path = os.path.join(root, MANIFEST_NAME)
    if not os.path.isfile(manifest_path):
        return {"ok": False, "error": "MANIFEST.sha256 missing", "checked": 0, "mismatches": []}
    mismatches: List[str] = []
    checked = 0
    with open(manifest_path, "r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            expected, rel = line.split("  ", 1)
            full = os.path.join(root, rel)
            if not os.path.isfile(full):
                mismatches.append(f"missing:{rel}")
                continue
            actual = sha256_file(full)
            checked += 1
            if actual != expected:
                mismatches.append(f"changed:{rel}")
    return {"ok": len(mismatches) == 0, "checked": checked, "mismatches": mismatches}


def selftest() -> int:
    res = verify_manifest(BASE_DIR)
    if not res["ok"]:
        return 0
    if int(res["checked"]) < 10:
        return 0
    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--write":
        entries = write_manifest(BASE_DIR)
        print(json.dumps({"ok": True, "files": len(entries)}, sort_keys=True))
        raise SystemExit(0)
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(verify_manifest(BASE_DIR), sort_keys=True))
