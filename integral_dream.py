#!/usr/bin/env python3
"""integral_dream.py — Offline Dream / Consolidation Cycle for Integral (∫).

Runs when idle or charging:
  - Scans recent traces to find repeated sources and dominant organs
  - Computes pure-integer Mind Area share (%)
  - Emits a compact one-line daily digest
  - Flags stale noise for compaction so the mind wakes up lighter
"""

from __future__ import annotations

import json
import sys
from typing import Any, Dict, List

ORGANS = ("mneme", "kerykon", "zeux", "cruor", "eikon")


def dream_cycle(traces: List[Dict[str, Any]], *, idle: bool = True, charging: bool = True) -> Dict[str, Any]:
    """Consolidate recent traces into a compact digest when idle and charging."""
    if not (idle and charging):
        return {"ok": True, "ran": False, "reason": "waiting for idle+charging"}

    runs = len(traces)
    if runs == 0:
        return {
            "ok": True,
            "ran": True,
            "runs": 0,
            "peak_organ": "none",
            "peak_pct": 0,
            "held_total": 0,
            "denied_total": 0,
            "digest": "∫ digest: quiet cycle · 0 runs",
        }

    hits: Dict[str, int] = {o: 0 for o in ORGANS}
    held_total = 0
    denied_total = 0
    source_counts: Dict[str, int] = {}

    for tr in traces:
        src = str(tr.get("source", "cli"))
        source_counts[src] = source_counts.get(src, 0) + 1
        held_total += len(tr.get("held", []))
        if tr.get("scar_decision") == "deny":
            denied_total += 1
        for o in tr.get("executed", []):
            if o in hits:
                hits[o] += 1

    total_hits = sum(hits.values())
    peak_organ = max(hits, key=lambda k: hits[k]) if total_hits > 0 else "none"
    peak_pct = ((hits[peak_organ] * 100) // total_hits) if (total_hits > 0 and peak_organ != "none") else 0
    top_source = max(source_counts, key=lambda k: source_counts[k]) if source_counts else "cli"

    scar_note = f"{denied_total} denied" if denied_total > 0 else "scar clean"
    digest = (
        f"∫ digest: {runs} runs · peak {peak_organ} ({peak_pct}%) · "
        f"top {top_source} · {held_total} held · {scar_note}"
    )

    return {
        "ok": True,
        "ran": True,
        "runs": runs,
        "peak_organ": peak_organ,
        "peak_pct": peak_pct,
        "top_source": top_source,
        "held_total": held_total,
        "denied_total": denied_total,
        "digest": digest,
    }


def selftest() -> int:
    # Skips cleanly when active or unplugged.
    skipped = dream_cycle([], idle=False, charging=True)
    if skipped["ran"] is not False:
        return 0

    sample = [
        {"source": "thal", "scar_decision": "allow", "executed": ["mneme", "zeux"], "held": []},
        {"source": "thal", "scar_decision": "confirm", "executed": ["zeux", "cruor"], "held": ["kerykon"]},
        {"source": "cli", "scar_decision": "deny", "executed": ["zeux"], "held": []},
    ]
    res = dream_cycle(sample, idle=True, charging=True)
    if not res["ran"] or res["runs"] != 3:
        return 0
    if res["peak_organ"] != "zeux" or res["peak_pct"] != 60:
        return 0
    if res["top_source"] != "thal" or res["held_total"] != 1 or res["denied_total"] != 1:
        return 0
    if "∫ digest:" not in res["digest"]:
        return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(dream_cycle([], idle=True, charging=True), ensure_ascii=False, sort_keys=True))
