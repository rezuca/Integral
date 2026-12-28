#!/usr/bin/env python3
"""integral_metrics.py — Pure-integer telemetry aggregator over Mneme trace journals."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any, Dict, List

import integral_loop


def summarize_traces(traces: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Compute run count, integer average total weight, Scar counts, and organ hits."""
    runs = len(traces)
    total_sum = 0
    scar_counts: Dict[str, int] = {"allow": 0, "confirm": 0, "deny": 0}
    organ_hits: Dict[str, int] = {
        "mneme": 0, "kerykon": 0, "zeux": 0, "cruor": 0, "eikon": 0,
    }
    held_total = 0

    for tr in traces:
        total_sum += int(tr.get("total", 0))
        scar = str(tr.get("scar_decision", "deny"))
        if scar in scar_counts:
            scar_counts[scar] += 1
        for org in tr.get("executed", []):
            if org in organ_hits:
                organ_hits[org] += 1
        held_total += len(tr.get("held", []))

    avg_total = (total_sum // runs) if runs > 0 else 0
    return {
        "runs": runs,
        "avg_total": avg_total,
        "held_events": held_total,
        "scar_counts": scar_counts,
        "organ_hits": organ_hits,
    }


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "trace.jsonl")
        integral_loop.commit_trace(
            {
                "source": "cli",
                "scar_decision": "allow",
                "total": 2000,
                "executed": {"mneme": "ok", "zeux": "ok"},
                "held": [],
                "skipped": ["kerykon", "cruor", "eikon"],
            },
            trace_path=path,
        )
        integral_loop.commit_trace(
            {
                "source": "thal",
                "scar_decision": "confirm",
                "total": 3000,
                "executed": {"mneme": "ok", "zeux": "ok", "cruor": "ok"},
                "held": ["kerykon"],
                "skipped": ["eikon"],
            },
            trace_path=path,
        )
        traces = integral_loop.read_recent_traces(limit=10, trace_path=path)
        stats = summarize_traces(traces)
        if stats["runs"] != 2:
            return 0
        if stats["avg_total"] != 2500:
            return 0
        if stats["held_events"] != 1:
            return 0
        if stats["scar_counts"]["allow"] != 1 or stats["scar_counts"]["confirm"] != 1:
            return 0
        if stats["organ_hits"]["zeux"] != 2 or stats["organ_hits"]["cruor"] != 1:
            return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(summarize_traces(integral_loop.read_recent_traces(limit=500)), sort_keys=True))
