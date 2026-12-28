#!/usr/bin/env python3
"""integral_scheduler.py — Local heartbeat & autonomous tick runner for Integral (∫).

Termux-safe, zero-dependency scheduler using pure integer epoch timestamps:
  - Evaluates trace count for compaction threshold
  - Triggers offline dream consolidation when idle & charging (with cooldown)
  - Persists active dual-dial mode (explorer | balanced | monk) and last-run times
  - Designed for one-shot `--tick` calls from cron or termux-job-scheduler
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from typing import Any, Dict, List

import integral_compact
import integral_confirm
import integral_dream
import integral_loop
import integral_organs

VALID_MODES = ("explorer", "balanced", "monk")
DEFAULT_DREAM_COOLDOWN_S = 3600
DEFAULT_COMPACT_THRESHOLD = 200


def default_state_path() -> str:
    base = os.environ.get("INTEGRAL_HOME") or os.environ.get("TMPDIR") or tempfile.gettempdir()
    return os.path.join(base, "integral_scheduler_state.json")


def _load_state(path: str | None = None) -> Dict[str, Any]:
    target = path or default_state_path()
    try:
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return {
        "mode": "balanced",
        "last_tick_s": 0,
        "last_dream_s": 0,
        "last_compact_s": 0,
        "ticks": 0,
    }


def _save_state(state: Dict[str, Any], path: str | None = None) -> None:
    target = path or default_state_path()
    parent = os.path.dirname(target)
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{target}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, sort_keys=True)
    os.replace(tmp, target)


def get_mode(state_path: str | None = None) -> str:
    mode = str(_load_state(state_path).get("mode", "balanced"))
    return mode if mode in VALID_MODES else "balanced"


def set_mode(mode: str, state_path: str | None = None) -> Dict[str, Any]:
    cleaned = mode.strip().lower()
    if cleaned not in VALID_MODES:
        return {"ok": False, "error": f"invalid mode: {mode}", "valid": list(VALID_MODES)}
    state = _load_state(state_path)
    state["mode"] = cleaned
    _save_state(state, state_path)
    return {"ok": True, "mode": cleaned}


def run_tick(
    *,
    idle: bool = False,
    charging: bool = False,
    now_s: int | None = None,
    dream_cooldown_s: int = DEFAULT_DREAM_COOLDOWN_S,
    compact_threshold: int = DEFAULT_COMPACT_THRESHOLD,
    trace_path: str | None = None,
    queue_path: str | None = None,
    state_path: str | None = None,
) -> Dict[str, Any]:
    """Run one deterministic heartbeat tick with integer cooldowns."""
    ts = int(now_s if now_s is not None else time.time())
    state = _load_state(state_path)
    traces = integral_loop.read_recent_traces(limit=max(200, compact_threshold + 10), trace_path=trace_path)
    held = integral_confirm.list_held(queue_path=queue_path)
    organs = integral_organs.probe_availability()

    actions: List[str] = []
    dream_result: Dict[str, Any] | None = None
    compact_result: Dict[str, Any] | None = None

    last_dream = int(state.get("last_dream_s", 0))
    if idle and charging and (ts - last_dream) >= int(dream_cooldown_s):
        dream_result = integral_dream.dream_cycle(traces, idle=idle, charging=charging)
        state["last_dream_s"] = ts
        actions.append("dream")

    if len(traces) >= int(compact_threshold):
        compact_result = integral_compact.compact_traces(trace_path=trace_path)
        state["last_compact_s"] = ts
        actions.append("compact")

    state["last_tick_s"] = ts
    state["ticks"] = int(state.get("ticks", 0)) + 1
    _save_state(state, state_path)

    return {
        "ok": True,
        "ts": ts,
        "mode": state.get("mode", "balanced"),
        "ticks": state["ticks"],
        "held_count": len(held),
        "trace_count": len(traces),
        "online_organs": sorted(k for k, v in organs.items() if v),
        "actions": actions,
        "dream": dream_result,
        "compact": compact_result,
    }


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        sp = os.path.join(tmp, "state.json")
        tp = os.path.join(tmp, "trace.jsonl")
        qp = os.path.join(tmp, "queue.json")

        if get_mode(sp) != "balanced":
            return 0
        if not set_mode("monk", sp)["ok"] or get_mode(sp) != "monk":
            return 0
        if set_mode("invalid", sp)["ok"]:
            return 0

        # Active tick should not dream.
        t1 = run_tick(idle=False, charging=True, now_s=1000, state_path=sp, trace_path=tp, queue_path=qp)
        if not t1["ok"] or "dream" in t1["actions"] or t1["ticks"] != 1:
            return 0

        # Idle + charging after cooldown triggers dream once.
        t2 = run_tick(idle=True, charging=True, now_s=5000, dream_cooldown_s=3600, state_path=sp, trace_path=tp, queue_path=qp)
        if "dream" not in t2["actions"] or not t2["dream"] or not t2["dream"]["ran"]:
            return 0

        # Immediate repeat inside cooldown must skip dream.
        t3 = run_tick(idle=True, charging=True, now_s=5100, dream_cooldown_s=3600, state_path=sp, trace_path=tp, queue_path=qp)
        if "dream" in t3["actions"] or t3["ticks"] != 3:
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    idle = "--idle" in argv
    charging = "--charging" in argv
    print(json.dumps(run_tick(idle=idle, charging=charging), ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
