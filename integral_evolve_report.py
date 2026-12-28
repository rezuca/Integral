#!/usr/bin/env python3
"""integral_evolve_report.py — Read-only evolution observability report for Integral (∫).

Aggregates live state from Grow, RSI, Pulse hash chain, MicroMemory, and SelfImprover
into a single JSON report or a self-contained, zero-CDN obsidian+crimson HTML snapshot.
"""

from __future__ import annotations

import html
import json
import os
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

import integral_adversary
import integral_grow
import integral_micro_memory
import integral_pulse
import integral_rsi
import integral_self_improve


def build_report(
    grow: Optional[integral_grow.GrowEngine] = None,
    rsi: Optional[integral_rsi.RSIEngine] = None,
    pulse_log: Optional[str] = None,
    run_redteam: bool = False,
) -> Dict[str, Any]:
    """Assemble a complete read-only snapshot of Integral's self-evolution state."""
    eng = grow or integral_grow.GrowEngine()
    rsi_eng = rsi or integral_rsi.RSIEngine(grow=eng)
    health = eng.audit_health()
    pulse_info = integral_pulse.verify_pulse_log(pulse_log)
    rsi_status = rsi_eng.status(tail=10)
    mm = integral_micro_memory.MicroMemory(integral_micro_memory.default_path())
    si = integral_self_improve.SelfImprover()

    skills_out: List[Dict[str, Any]] = []
    for meta in eng.list_skills():
        entry = {
            "name": meta["name"],
            "status": meta.get("status", "unknown"),
            "score": int(meta.get("score", 0)),
            "bytes": int(meta.get("bytes", 0)),
            "uses": int(meta.get("uses", 0)),
            "wins": int(meta.get("wins", 0)),
            "failures": int(meta.get("failures", 0)),
            "origin": str(meta.get("origin", "")),
            "sha12": str(meta.get("sha256", ""))[:12],
            "has_rollback": bool(meta.get("parent_sha256")),
        }
        if run_redteam and entry["status"] == "active":
            rt = integral_adversary.redteam_skill(entry["name"], grow=eng)
            entry["redteam_score"] = int(rt.get("score", 0))
            entry["redteam_ok"] = bool(rt.get("ok"))
        skills_out.append(entry)

    return {
        "ok": bool(health.get("ok") and pulse_info.get("ok")),
        "generated_at": int(time.time()),
        "health": health,
        "skills": skills_out,
        "rsi": rsi_status,
        "pulse": pulse_info,
        "memory_facts": len(mm.facts),
        "tuner_params": dict(si.params),
        "immutable_gates": sorted(integral_self_improve.IMMUTABLE_KEYS),
    }


def render_html(report: Dict[str, Any]) -> str:
    """Render a zero-CDN obsidian + bone-white + crimson HTML snapshot."""
    rows = []
    for s in report.get("skills", []):
        st = html.escape(str(s["status"]))
        badge_cls = "ok" if st == "active" else "bad"
        rb = "yes" if s["has_rollback"] else "no"
        rt_cell = f"{s['redteam_score']}/1000" if "redteam_score" in s else "—"
        rows.append(
            f"<tr><td><code>{html.escape(s['name'])}</code></td>"
            f"<td><span class='badge {badge_cls}'>{st}</span></td>"
            f"<td>{s['score']}</td><td>{rt_cell}</td>"
            f"<td>{s['uses']} ({s['wins']}W/{s['failures']}F)</td>"
            f"<td>{s['bytes']} B</td><td><code>{html.escape(s['sha12'])}</code></td><td>{rb}</td></tr>"
        )
    table_body = "\n".join(rows) or "<tr><td colspan='8' class='muted'>No skills registered yet.</td></tr>"
    meta = report.get("rsi", {}).get("meta", {})
    pulse = report.get("pulse", {})
    gates = ", ".join(html.escape(g) for g in report.get("immutable_gates", []))
    head = html.escape(str(pulse.get("head", "none")))
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Integral (∫) — Evolution Report</title>
<style>
  :root {{ --bg:#050505; --panel:#0d0d10; --ink:#f4f4f5; --muted:#a1a1aa; --accent:#e62243; --line:#27272a; }}
  body {{ margin:0; font-family:ui-monospace,SFMono-Regular,Menlo,monospace; background:var(--bg); color:var(--ink); padding:24px; }}
  .wrap {{ max-width:980px; margin:0 auto; }}
  h1 {{ font-size:22px; margin:0 0 6px; letter-spacing:0.02em; }}
  .sub {{ color:var(--muted); font-size:13px; margin:0 0 20px; }}
  .grid {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(170px,1fr)); gap:12px; margin-bottom:20px; }}
  .card {{ background:var(--panel); border:1px solid var(--line); padding:14px; border-radius:6px; }}
  .label {{ color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:0.08em; }}
  .val {{ font-size:22px; margin-top:4px; color:var(--ink); }}
  .accent {{ color:var(--accent); }}
  table {{ width:100%; border-collapse:collapse; background:var(--panel); border:1px solid var(--line); border-radius:6px; overflow:hidden; font-size:13px; }}
  th, td {{ padding:10px 12px; border-bottom:1px solid var(--line); text-align:left; }}
  th {{ color:var(--muted); font-size:11px; text-transform:uppercase; letter-spacing:0.06em; }}
  .badge {{ padding:2px 8px; border-radius:999px; font-size:11px; }}
  .badge.ok {{ background:#14281d; color:#86efac; }}
  .badge.bad {{ background:#35131a; color:#fda4af; }}
  .muted {{ color:var(--muted); }}
  .foot {{ margin-top:18px; font-size:12px; color:var(--muted); }}
</style>
</head>
<body>
<div class="wrap">
  <h1><span class="accent">∫</span> Integral — Evolution Report</h1>
  <p class="sub">Integrate what is needed. Carve away what is not.</p>
  <div class="grid">
    <div class="card"><div class="label">Active Skills</div><div class="val">{report['health']['active']}</div></div>
    <div class="card"><div class="label">Quarantined</div><div class="val">{report['health']['quarantined']}</div></div>
    <div class="card"><div class="label">RSI Generations</div><div class="val">{meta.get('generations_total', 0)}</div></div>
    <div class="card"><div class="label">RSI Promotions</div><div class="val">{meta.get('promotions_total', 0)}</div></div>
    <div class="card"><div class="label">Mutation Budget</div><div class="val">{meta.get('mutations_per_gen', 0)}</div></div>
    <div class="card"><div class="label">Pulse Chain Head</div><div class="val" style="font-size:14px;padding-top:6px;"><code>{head}</code></div></div>
  </div>
  <table>
    <thead><tr><th>Skill</th><th>Status</th><th>Score</th><th>Red-Team</th><th>Uses</th><th>Size</th><th>SHA</th><th>Rollback</th></tr></thead>
    <tbody>{table_body}</tbody>
  </table>
  <p class="foot">Immutable safety gates: {gates} · Micro-memory facts: {report['memory_facts']} · Pulse entries: {pulse.get('entries', 0)}</p>
</div>
</body>
</html>
"""


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_erep_test_") as td:
        grow = integral_grow.GrowEngine(root=os.path.join(td, "skills"))
        rsi = integral_rsi.RSIEngine(grow=grow, root=os.path.join(td, "rsi"))
        grow.seed_defaults()
        rep = build_report(grow=grow, rsi=rsi, pulse_log=os.path.join(td, "pulse.jsonl"), run_redteam=True)
        if not rep.get("ok") or len(rep["skills"]) != 2:
            return 0
        if any(s.get("redteam_score") != 1000 for s in rep["skills"]):
            return 0
        doc = render_html(rep)
        if "<!doctype html>" not in doc.lower() or "energy_estimator" not in doc:
            return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    rep = build_report(run_redteam="--redteam" in argv[1:])
    if "--html" in argv[1:]:
        idx = argv.index("--html")
        if idx + 1 < len(argv):
            out_path = argv[idx + 1]
            parent = os.path.dirname(os.path.abspath(out_path))
            os.makedirs(parent, exist_ok=True)
            with open(out_path, "w", encoding="utf-8") as f:
                f.write(render_html(rep))
            print(json.dumps({"ok": True, "html": out_path, "skills": len(rep["skills"])}, sort_keys=True))
            return 0
    print(json.dumps(rep, sort_keys=True))
    return 0 if rep.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
