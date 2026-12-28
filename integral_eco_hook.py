#!/usr/bin/env python3
"""integral_eco_hook.py — Live ecosystem hook for Integral (∫) <-> Nema / Kerykon / Zeux.

Wires `integral_pulse`, `integral_propose`, and `integral_swarm_mission` cleanly
into the existing signed Nema bridge (`127.0.0.1:7331`):
  - `pulse_and_emit()`: runs a hash-chained evolution pulse and emits a signed
    `integral.pulse` event to Nema (degrades cleanly when Nema is offline)
  - `propose_and_emit()`: routes a draft request through `integral_propose`
    (with mandatory `redteam` gating) and reports the outcome to Nema
  - `handle_trigger(event)`: dispatches inbound Nema / Kerykon triggers
    (`pulse`, `swarm`, `estop-all`, `report`) safely
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any, Dict, List, Optional

import integral_connect
import integral_evolve_report
import integral_grow
import integral_nema
import integral_propose
import integral_pulse
import integral_rsi
import integral_subbot
import integral_swarm_mission


def _nema_secret() -> str:
    return os.environ.get("INTEGRAL_NEMA_SECRET", "integral-local")


def _nema_url() -> str:
    return os.environ.get("INTEGRAL_NEMA_URL", integral_nema.DEFAULT_NEMA_URL)


def _emit_best_effort(event: Dict[str, Any], *, url: Optional[str] = None, secret: Optional[str] = None) -> Dict[str, Any]:
    target = url or _nema_url()
    sec = secret or _nema_secret()
    res = integral_nema.push_event(event, url=target, secret=sec, retries=0, timeout_s=0.4)
    return {
        "delivered": bool(res.get("ok")),
        "url": target,
        "offline_fallback": not bool(res.get("ok")),
    }


def pulse_and_emit(
    rsi_gens: int = 1,
    *,
    grow: Optional[integral_grow.GrowEngine] = None,
    rsi: Optional[integral_rsi.RSIEngine] = None,
    log_path: Optional[str] = None,
    nema_url: Optional[str] = None,
    nema_secret: Optional[str] = None,
) -> Dict[str, Any]:
    """Run one evolution pulse and emit a signed `integral.pulse` event to Nema."""
    pulse = integral_pulse.run_pulse(rsi_gens=rsi_gens, grow=grow, rsi=rsi, log_path=log_path)
    event = {
        "type": "integral.pulse",
        "ok": bool(pulse.get("ok")),
        "skills_active": int(pulse.get("skills_active", 0)),
        "skills_quarantined": int(pulse.get("skills_quarantined", 0)),
        "chain_head": str(pulse.get("chain_sha256", ""))[:12],
        "redteam": pulse.get("redteam", {}),
        "rsi": pulse.get("rsi", {}),
    }
    nema = _emit_best_effort(event, url=nema_url, secret=nema_secret)
    return {"ok": bool(pulse.get("ok")), "pulse": pulse, "nema": nema}


def propose_and_emit(
    name: str,
    goal: str,
    *,
    candidate_text: Optional[str] = None,
    endpoint: Optional[str] = None,
    model: str = "",
    rsi_gens: int = 0,
    benchmark_cases: Optional[List[Dict[str, Any]]] = None,
    grow: Optional[integral_grow.GrowEngine] = None,
    nema_url: Optional[str] = None,
    nema_secret: Optional[str] = None,
) -> Dict[str, Any]:
    """Draft/vet/promote a skill via `integral_propose` and emit outcome to Nema."""
    ep = endpoint or os.environ.get("INTEGRAL_LLM_ENDPOINT")
    res = integral_propose.propose_skill(
        name,
        goal,
        candidate_text=candidate_text,
        endpoint=ep,
        model=model or os.environ.get("INTEGRAL_LLM_MODEL", ""),
        api_key=os.environ.get("INTEGRAL_LLM_KEY", ""),
        benchmark_cases=benchmark_cases,
        rsi_gens=rsi_gens,
        require_redteam=True,
        grow=grow,
    )
    event = {
        "type": "integral.skill_proposed",
        "name": name,
        "ok": bool(res.get("ok")),
        "stage": str(res.get("stage", "promoted" if res.get("ok") else "unknown")),
    }
    nema = _emit_best_effort(event, url=nema_url, secret=nema_secret)
    return {"ok": bool(res.get("ok")), "proposal": res, "nema": nema}


def handle_trigger(
    event: Dict[str, Any],
    *,
    grow: Optional[integral_grow.GrowEngine] = None,
    rsi: Optional[integral_rsi.RSIEngine] = None,
    log_path: Optional[str] = None,
    root: Optional[str] = None,
) -> Dict[str, Any]:
    """Safely dispatch an inbound trigger event from Nema or Kerykon."""
    if not isinstance(event, dict):
        return {"ok": False, "error": "invalid_event"}
    action = str(event.get("action", "")).strip().lower()

    if action == "pulse":
        gens = max(1, min(3, int(event.get("gens", 1))))
        res = integral_pulse.run_pulse(rsi_gens=gens, grow=grow, rsi=rsi, log_path=log_path)
        return {"ok": bool(res.get("ok")), "action": "pulse", "result": res}
    if action == "swarm":
        res = integral_swarm_mission.run_mission(root=root)
        return {"ok": bool(res.get("ok")), "action": "swarm", "result": res}
    if action == "estop-all":
        mgr = integral_subbot.SubBotManager(
            root=os.path.join(root, "subbots") if root else None,
            grow=grow,
        )
        return {"ok": True, "action": "estop-all", "result": mgr.estop_all()}
    if action == "report":
        res = integral_evolve_report.build_report(grow=grow, rsi=rsi, pulse_log=log_path)
        return {"ok": bool(res.get("ok")), "action": "report", "result": res}
    if action == "discover":
        return {"ok": True, "action": "discover", "result": integral_connect.discover(check_tcp=False)}

    return {"ok": False, "error": "unknown_trigger_action", "action": action}


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_ecohook_test_") as td:
        grow = integral_grow.GrowEngine(root=os.path.join(td, "skills"))
        rsi = integral_rsi.RSIEngine(grow=grow, root=os.path.join(td, "rsi"))
        lp = os.path.join(td, "pulse.jsonl")

        # 1. pulse_and_emit succeeds cleanly even when Nema is offline (graceful fallback)
        pe = pulse_and_emit(rsi_gens=1, grow=grow, rsi=rsi, log_path=lp, nema_url="http://127.0.0.1:1/event")
        if not pe.get("ok") or not pe["nema"]["offline_fallback"]:
            return 0

        # 2. Inbound trigger dispatch works for report, swarm, estop-all, and rejects unknown
        rep = handle_trigger({"action": "report"}, grow=grow, rsi=rsi, log_path=lp)
        if not rep.get("ok") or rep["action"] != "report":
            return 0
        sw = handle_trigger({"action": "swarm"}, root=td)
        if not sw.get("ok") or sw["action"] != "swarm":
            return 0
        es = handle_trigger({"action": "estop-all"}, root=td, grow=grow)
        if not es.get("ok") or es["action"] != "estop-all":
            return 0
        unk = handle_trigger({"action": "rm_rf"})
        if unk.get("ok"):
            return 0

        # 3. propose_and_emit blocks unsafe LLM drafts via mandatory redteam/AST gate
        bad = propose_and_emit(
            "bad_eco_skill",
            "unsafe",
            candidate_text="```python\nimport os\ndef run(p): return {'ok': True}\ndef selftest(): return True\n```",
            grow=grow,
            nema_url="http://127.0.0.1:1/event",
        )
        if bad.get("ok"):
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps(pulse_and_emit(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
