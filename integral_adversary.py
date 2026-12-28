#!/usr/bin/env python3
"""integral_adversary.py — Automated adversarial edge-case red-teamer for Integral (∫) skills.

Stress-tests candidate or promoted `integral_grow` micro-skills inside an isolated
`python3 -I` subprocess against deterministic nasty payloads so weak `selftest()`
functions can't hide crash-on-bad-input bugs:
  - empty dicts, missing keys, null values
  - negative numbers, zeros, huge integers (10**12)
  - wrong types (strings, lists, bools)
  - long strings and unicode/bidi control characters

Invariant: `run(payload)` must never hang or crash, and must always return a
JSON-serializable `dict` containing a boolean `ok` field.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from typing import Any, Dict, List

import integral_grow

ADVERSARIAL_CASES: List[Dict[str, Any]] = [
    {"label": "empty_dict", "payload": {}},
    {"label": "null_fields", "payload": {"steps": None, "weight": None, "parallel": None, "v": None, "items": None}},
    {"label": "negative_nums", "payload": {"steps": -999, "weight": -1, "parallel": -5, "v": -100, "lo": -1, "hi": -10}},
    {"label": "zero_fields", "payload": {"steps": 0, "weight": 0, "parallel": 0, "v": 0, "lo": 0, "hi": 0}},
    {"label": "huge_ints", "payload": {"steps": 10**12, "weight": 10**9, "parallel": 10**6, "v": 10**15}},
    {"label": "wrong_types", "payload": {"steps": "abc", "weight": [], "parallel": {}, "v": "nope", "items": "not_a_list"}},
    {"label": "bool_types", "payload": {"steps": True, "weight": False, "parallel": False, "v": True}},
    {"label": "long_str", "payload": {"name": "x" * 2000, "text": "y" * 2000, "items": [{"name": "z" * 500}]}},
    {"label": "unicode_bidi", "payload": {"name": "test\u202eevil\u200bनमस्ते", "items": [{"name": "∫−", "impact": 1, "likelihood": 1}]}},
    {"label": "empty_list", "payload": {"items": []}},
]


def redteam_source(source: str, timeout_s: int = 4) -> Dict[str, Any]:
    """Run adversarial payloads against `source` inside isolated `python3 -I`."""
    harness = """
import json, sys
skill_path = sys.argv[1]
cases = json.loads(sys.argv[2])
ns = {}
with open(skill_path, "r", encoding="utf-8") as f:
    code = f.read()
exec(compile(code, skill_path, "exec"), ns)
run_fn = ns["run"]
failures = []
passed = 0
for case in cases:
    label = case["label"]
    try:
        out = run_fn(case["payload"])
        if not isinstance(out, dict) or not isinstance(out.get("ok"), bool):
            failures.append({"case": label, "reason": "bad_contract_type"})
            continue
        json.dumps(out)
        passed += 1
    except Exception as exc:
        failures.append({"case": label, "reason": type(exc).__name__})
total = len(cases)
score = (passed * 1000 // total) if total else 0
print(json.dumps({"ok": len(failures) == 0, "passed": passed, "total": total, "score": score, "failures": failures}, sort_keys=True))
"""
    with tempfile.TemporaryDirectory(prefix="integral_adv_") as td:
        p = os.path.join(td, "candidate.py")
        with open(p, "w", encoding="utf-8") as f:
            f.write(source)
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", harness, p, json.dumps(ADVERSARIAL_CASES)],
                cwd=td,
                capture_output=True,
                text=True,
                timeout=max(1, int(timeout_s)),
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "passed": 0, "total": len(ADVERSARIAL_CASES), "score": 0, "error": "timeout", "failures": [{"case": "all", "reason": "timeout"}]}
        if proc.returncode != 0:
            return {"ok": False, "passed": 0, "total": len(ADVERSARIAL_CASES), "score": 0, "error": "crash", "stderr": (proc.stderr or "").strip()[:240], "failures": [{"case": "load", "reason": "crash"}]}
        line = (proc.stdout or "").strip().splitlines()[-1] if (proc.stdout or "").strip() else ""
        try:
            return json.loads(line)
        except json.JSONDecodeError:
            return {"ok": False, "passed": 0, "total": len(ADVERSARIAL_CASES), "score": 0, "error": "invalid_output", "failures": []}


def redteam_skill(name: str, grow: integral_grow.GrowEngine | None = None) -> Dict[str, Any]:
    """Red-team an already-promoted active skill by name."""
    eng = grow or integral_grow.GrowEngine()
    meta = eng.registry["skills"].get(name)
    if not meta:
        return {"ok": False, "error": "skill_not_found", "skill": name}
    p = os.path.join(eng.active_dir, f"{name}.py")
    if not os.path.isfile(p):
        return {"ok": False, "error": "skill_file_missing", "skill": name}
    with open(p, "r", encoding="utf-8") as f:
        src = f.read()
    res = redteam_source(src)
    res["skill"] = name
    return res


def selftest() -> int:
    # 1. Hardened skill passes 100% of adversarial payloads cleanly
    hardened = '''
def run(payload):
    if not isinstance(payload, dict):
        return {"ok": False, "error": "bad_payload"}
    raw = payload.get("steps", 0)
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 0 or raw > 10**9:
        return {"ok": False, "error": "invalid_steps"}
    return {"ok": True, "doubled": raw * 2}

def selftest():
    return run({"steps": 3}).get("doubled") == 6
'''
    ok_res = redteam_source(hardened)
    if not ok_res.get("ok") or ok_res.get("score") != 1000:
        return 0

    # 2. Fragile skill that crashes on None / string / negative gets caught immediately
    fragile = '''
def run(payload):
    x = int(payload["steps"])
    return {"ok": True, "v": x}

def selftest():
    return run({"steps": 1})["v"] == 1
'''
    bad_res = redteam_source(fragile)
    if bad_res.get("ok") or not bad_res.get("failures"):
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    if len(argv) >= 2:
        res = redteam_skill(argv[1])
        print(json.dumps(res, sort_keys=True))
        return 0 if res.get("ok") else 1
    print(json.dumps({"ok": False, "usage": "integral_adversary.py <skill_name|--selftest>"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
