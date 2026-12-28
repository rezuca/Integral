#!/usr/bin/env python3
"""integral_rules.py — Declarative JSON rule engine for Integral Intelligence (∫).

Applies safe, zero-eval rules over an intent + device context:
  when: { source, contains, battery_lt }
  then: { force_need, force_disable, max_active }
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any, Dict, List


def load_rules(path: str) -> List[Dict[str, Any]]:
    if not path or not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            return data if isinstance(data, list) else []
    except (OSError, json.JSONDecodeError):
        return []


def _matches(when: Dict[str, Any], intent: Dict[str, Any], battery: int | None) -> bool:
    if "source" in when and intent.get("source") != when["source"]:
        return False
    if "contains" in when:
        needle = str(when["contains"]).lower()
        hay = str(intent.get("text", "")).lower()
        if needle not in hay:
            return False
    if "battery_lt" in when:
        if battery is None or battery >= int(when["battery_lt"]):
            return False
    return True


def apply_rules(
    rules: List[Dict[str, Any]],
    intent: Dict[str, Any],
    available: Dict[str, bool],
    *,
    max_active: int = 2,
    battery: int | None = None,
) -> Dict[str, Any]:
    """Evaluate declarative rules without mutating inputs."""
    out_intent = dict(intent)
    out_avail = dict(available)
    out_max = max_active
    matched: List[str] = []

    for rule in rules:
        when = rule.get("when") or {}
        then = rule.get("then") or {}
        if not isinstance(when, dict) or not isinstance(then, dict):
            continue
        if not _matches(when, out_intent, battery):
            continue
        matched.append(str(rule.get("id", "rule")))
        for key in then.get("force_need", []):
            flag = f"need_{key}"
            if flag in out_intent:
                out_intent[flag] = True
        for org in then.get("force_disable", []):
            if org in out_avail:
                out_avail[org] = False
        if "max_active" in then:
            out_max = min(out_max, max(0, int(then["max_active"])))

    return {
        "intent": out_intent,
        "available": out_avail,
        "max_active": out_max,
        "matched": matched,
    }


def selftest() -> int:
    rules = [
        {
            "id": "low_battery_shed",
            "when": {"battery_lt": 20},
            "then": {"force_disable": ["eikon"], "max_active": 1},
        },
        {
            "id": "thal_invoice_recall",
            "when": {"source": "thal", "contains": "invoice"},
            "then": {"force_need": ["mem"]},
        },
    ]
    intent = {
        "source": "thal",
        "text": "shared invoice pdf",
        "need_reason": True,
        "need_voice": False,
        "need_image": True,
        "need_action": False,
        "need_mem": False,
    }
    avail = {"mneme": True, "kerykon": True, "zeux": True, "cruor": True, "eikon": True}

    res = apply_rules(rules, intent, avail, max_active=2, battery=15)
    if res["matched"] != ["low_battery_shed", "thal_invoice_recall"]:
        return 0
    if res["available"]["eikon"] is not False:
        return 0
    if res["max_active"] != 1:
        return 0
    if res["intent"]["need_mem"] is not True:
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        rpath = os.path.join(tmp, "rules.json")
        with open(rpath, "w", encoding="utf-8") as fh:
            json.dump(rules, fh)
        loaded = load_rules(rpath)
        if len(loaded) != 2:
            return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps({"ok": True, "engine": "integral-rules"}, sort_keys=True))
