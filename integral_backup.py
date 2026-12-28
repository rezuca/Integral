#!/usr/bin/env python3
"""integral_backup.py — Snapshot backup & restore for Integral Intelligence (∫) state."""

from __future__ import annotations

import json
import os
import sys
import tempfile
import zipfile
from typing import Any, Dict, List


def create_backup(out_zip: str, files: List[str]) -> Dict[str, Any]:
    """Pack existing state files (trace, queue, rules) into a zip snapshot."""
    added: List[str] = []
    with zipfile.ZipFile(out_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in files:
            if path and os.path.isfile(path):
                name = os.path.basename(path)
                zf.write(path, name)
                added.append(name)
    return {"ok": True, "archive": out_zip, "files": added}


def restore_backup(in_zip: str, dest_dir: str) -> Dict[str, Any]:
    """Restore snapshot entries safely into dest_dir (blocks path traversal)."""
    if not os.path.isfile(in_zip):
        return {"ok": False, "error": "archive not found"}
    os.makedirs(dest_dir, exist_ok=True)
    restored: List[str] = []
    with zipfile.ZipFile(in_zip, "r") as zf:
        for member in zf.namelist():
            base = os.path.basename(member)
            if not base or base in (".", ".."):
                continue
            target = os.path.join(dest_dir, base)
            with zf.open(member, "r") as src, open(target, "wb") as dst:
                dst.write(src.read())
            restored.append(base)
    return {"ok": True, "dest": dest_dir, "files": restored}


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        src_dir = os.path.join(tmp, "src")
        dst_dir = os.path.join(tmp, "dst")
        os.makedirs(src_dir, exist_ok=True)

        trace_p = os.path.join(src_dir, "trace.jsonl")
        queue_p = os.path.join(src_dir, "queue.json")
        with open(trace_p, "w", encoding="utf-8") as fh:
            fh.write('{"total":1000}\n')
        with open(queue_p, "w", encoding="utf-8") as fh:
            fh.write("{}")

        snap = os.path.join(tmp, "snap.zip")
        b = create_backup(snap, [trace_p, queue_p, os.path.join(src_dir, "missing.json")])
        if not b["ok"] or sorted(b["files"]) != ["queue.json", "trace.jsonl"]:
            return 0

        r = restore_backup(snap, dst_dir)
        if not r["ok"] or sorted(r["files"]) != ["queue.json", "trace.jsonl"]:
            return 0
        with open(os.path.join(dst_dir, "trace.jsonl"), "r", encoding="utf-8") as fh:
            if fh.read().strip() != '{"total":1000}':
                return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps({"ok": True, "tool": "integral-backup"}, sort_keys=True))
