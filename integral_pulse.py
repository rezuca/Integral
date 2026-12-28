#!/usr/bin/env python3
"""integral_pulse.py — Unified autonomous self-evolution heartbeat for Integral (∫).

Runs one safe, auditable, bounded maintenance + improvement cycle:
  1. Verifies `integral_grow` registry integrity (auto-seeds starter skills if empty)
  2. Red-teams active skills via `integral_adversary` (auto-rollbacks/quarantines failures)
  3. Runs a bounded `integral_rsi` optimization pass on benchmarked active skills
  4. Runs bounded `integral_self_improve` parameter reflection against recent traces
  5. Appends a SHA-256 hash-chained record to `INTEGRAL_HOME/pulse_log.jsonl`

Designed for manual runs, cron, or Termux heartbeat scheduling. Never modifies
immutable safety gates (`scar_decision`, `estop`, `stop_mm`, `shield_enabled`).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

import integral_adversary
import integral_grow
import integral_loop
import integral_metrics
import integral_rsi
import integral_self_improve


def _pulse_log_path() -> str:
    base = os.environ.get("INTEGRAL_HOME") or os.path.join(tempfile.gettempdir(), "integral_state")
    return os.path.join(base, "pulse_log.jsonl")


def _last_chain_hash(path: str) -> str:
    if not os.path.isfile(path):
        return "0" * 64
    last = ""
    with open(path, "r", encoding="utf-8") as f:
        for ln in f:
            if ln.strip():
                last = ln.strip()
    if not last:
        return "0" * 64
    try:
        return str(json.loads(last).get("chain_sha256", "0" * 64))
    except json.JSONDecodeError:
        return "0" * 64


def run_pulse(
    rsi_gens: int = 1,
    seed: int = 42,
    grow: Optional[integral_grow.GrowEngine] = None,
    rsi: Optional[integral_rsi.RSIEngine] = None,
    log_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Execute one full hash-chained self-evolution heartbeat."""
    eng = grow or integral_grow.GrowEngine()
    rsi_eng = rsi or integral_rsi.RSIEngine(grow=eng)
    lp = log_path or _pulse_log_path()

    seeded = False
    if not eng.registry["skills"]:
        eng.seed_defaults()
        seeded = True

    # 1. Integrity audit
    health_before = eng.audit_health()

    # 2. Adversarial red-team sweep on all active skills
    redteam_results: Dict[str, Dict[str, Any]] = {}
    quarantined_by_pulse: List[str] = []
    for name in sorted(list(eng.registry["skills"].keys())):
        meta = eng.registry["skills"][name]
        if meta.get("status") != "active":
            continue
        rt = integral_adversary.redteam_skill(name, grow=eng)
        redteam_results[name] = {
            "ok": bool(rt.get("ok")),
            "score": int(rt.get("score", 0)),
        }
        if not rt.get("ok"):
            if meta.get("parent_sha256"):
                eng.rollback(name)
            else:
                meta["status"] = "quarantined"
                eng._save_registry()
            quarantined_by_pulse.append(name)

    # 3. Bounded RSI pass on benchmarked active skills
    rsi_results: Dict[str, Dict[str, Any]] = {}
    for name in sorted(integral_rsi.DEFAULT_BENCHMARKS.keys()):
        meta = eng.registry["skills"].get(name)
        if not meta or meta.get("status") != "active":
            continue
        cyc = rsi_eng.run_cycle(name, generations=max(1, min(3, int(rsi_gens))), seed=seed)
        rsi_results[name] = {
            "ok": bool(cyc.get("ok")),
            "promotions": int(cyc.get("promotions", 0)),
            "fitness_gain": int(cyc.get("fitness_gain", 0)),
            "end_fitness": int(cyc.get("end_fitness", 0)),
        }

    # 4. Bounded parameter reflection from recent traces
    traces = integral_loop.read_recent_traces(limit=200)
    summary = integral_metrics.summarize_traces(traces)
    si = integral_self_improve.SelfImprover()
    tuning = si.reflect_and_tune({
        "near_misses": int(summary.get("held_total", 0)),
        "timeouts": int(summary.get("denied_total", 0)),
        "steady_error": 0,
        "avg_energy": 0,
    })

    health_after = eng.audit_health()

    record: Dict[str, Any] = {
        "ts": int(time.time()),
        "ok": bool(health_after["ok"]),
        "seeded": seeded,
        "skills_active": health_after["active"],
        "skills_quarantined": health_after["quarantined"],
        "quarantined_by_pulse": quarantined_by_pulse,
        "redteam": redteam_results,
        "rsi": rsi_results,
        "tuning_changed": bool(tuning.get("changed")),
        "prev_sha256": _last_chain_hash(lp),
    }
    digest = hashlib.sha256(json.dumps(record, sort_keys=True).encode("utf-8")).hexdigest()
    record["chain_sha256"] = digest

    os.makedirs(os.path.dirname(lp), exist_ok=True)
    with open(lp, "a", encoding="utf-8") as f:
        f.write(json.dumps(record, sort_keys=True) + "\n")

    return record


def verify_pulse_log(log_path: Optional[str] = None) -> Dict[str, Any]:
    """Verify the SHA-256 hash chain across `pulse_log.jsonl`."""
    lp = log_path or _pulse_log_path()
    if not os.path.isfile(lp):
        return {"ok": True, "entries": 0}
    prev = "0" * 64
    count = 0
    with open(lp, "r", encoding="utf-8") as f:
        for idx, raw in enumerate(f, start=1):
            line = raw.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                return {"ok": False, "error": "invalid_json", "line": idx}
            recorded = str(row.pop("chain_sha256", ""))
            if str(row.get("prev_sha256", "")) != prev:
                return {"ok": False, "error": "broken_prev_link", "line": idx}
            calc = hashlib.sha256(json.dumps(row, sort_keys=True).encode("utf-8")).hexdigest()
            if calc != recorded:
                return {"ok": False, "error": "hash_mismatch", "line": idx}
            prev = recorded
            count += 1
    return {"ok": True, "entries": count, "head": prev[:12]}


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_pulse_test_") as td:
        grow = integral_grow.GrowEngine(root=os.path.join(td, "skills"))
        rsi = integral_rsi.RSIEngine(grow=grow, root=os.path.join(td, "rsi"))
        lp = os.path.join(td, "pulse_log.jsonl")

        # 1. First pulse auto-seeds, red-teams both skills 1000/1000, runs RSI, logs chain
        r1 = run_pulse(rsi_gens=1, seed=11, grow=grow, rsi=rsi, log_path=lp)
        if not r1.get("ok") or not r1.get("seeded") or r1["skills_active"] != 2:
            return 0
        if r1["redteam"]["energy_estimator"]["score"] != 1000 or r1["redteam"]["risk_ranker"]["score"] != 1000:
            return 0

        # 2. Second pulse links cleanly to first
        r2 = run_pulse(rsi_gens=1, seed=12, grow=grow, rsi=rsi, log_path=lp)
        if not r2.get("ok") or r2["prev_sha256"] != r1["chain_sha256"]:
            return 0

        # 3. Hash chain verifies cleanly
        ver = verify_pulse_log(lp)
        if not ver.get("ok") or ver["entries"] != 2:
            return 0

        # 4. Inject a fragile active skill -> pulse catches and quarantines it automatically
        fragile = "def run(p):\n    return {'ok': True, 'v': int(p['steps'])}\ndef selftest():\n    return run({'steps': 1})['v'] == 1\n"
        grow.propose_and_promote("fragile_probe", fragile)
        r3 = run_pulse(rsi_gens=1, seed=13, grow=grow, rsi=rsi, log_path=lp)
        if "fragile_probe" not in r3["quarantined_by_pulse"]:
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    if len(argv) >= 2 and argv[1] == "--verify":
        res = verify_pulse_log()
        print(json.dumps(res, sort_keys=True))
        return 0 if res.get("ok") else 1
    print(json.dumps(run_pulse(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
