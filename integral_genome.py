#!/usr/bin/env python3
"""integral_genome.py — Portable, SHA-256-verified skill genome export/import for Integral (∫).

Lets Integral move evolved skills safely across devices (Termux, Linux, macOS,
Raspberry Pi, desktop) without ever bypassing local safety gates:
  - `export_genome(out_path)`: packs active skills + RSI meta + pulse chain head
    into one canonical JSON bundle sealed with a SHA-256 digest
  - `import_genome(in_path)`: verifies bundle digest first, then forces EVERY
    skill through `integral_grow.vet_source()`, `integral_adversary.redteam_source()`,
    and `integral_grow.propose_and_promote()` before activation on the target device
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
import integral_pulse
import integral_rsi


def _sha256_obj(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _atomic_write(path: str, content: str) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".genome_", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def export_genome(
    out_path: str,
    grow: Optional[integral_grow.GrowEngine] = None,
    rsi: Optional[integral_rsi.RSIEngine] = None,
    pulse_log: Optional[str] = None,
) -> Dict[str, Any]:
    """Export all active, hash-verified skills and RSI metadata into one sealed JSON bundle."""
    eng = grow or integral_grow.GrowEngine()
    rsi_eng = rsi or integral_rsi.RSIEngine(grow=eng)
    skills: List[Dict[str, Any]] = []

    for name in sorted(eng.registry["skills"].keys()):
        meta = eng.registry["skills"][name]
        if meta.get("status") != "active":
            continue
        src_path = os.path.join(eng.active_dir, f"{name}.py")
        if not os.path.isfile(src_path):
            continue
        with open(src_path, "r", encoding="utf-8") as f:
            src = f.read()
        src_sha = hashlib.sha256(src.encode("utf-8")).hexdigest()
        if src_sha != meta.get("sha256"):
            return {"ok": False, "error": "active_skill_tampered", "skill": name}
        skills.append({
            "name": name,
            "sha256": src_sha,
            "score": int(meta.get("score", 0)),
            "origin": str(meta.get("origin", "export")),
            "source": src,
        })

    pulse_info = integral_pulse.verify_pulse_log(pulse_log)
    payload: Dict[str, Any] = {
        "schema": "integral_genome",
        "exported_at": int(time.time()),
        "skills": skills,
        "rsi_meta": dict(rsi_eng.meta),
        "pulse_head": pulse_info.get("head", ""),
        "pulse_entries": int(pulse_info.get("entries", 0)),
    }
    bundle = {
        "payload": payload,
        "bundle_sha256": _sha256_obj(payload),
    }
    _atomic_write(out_path, json.dumps(bundle, indent=2, sort_keys=True) + "\n")
    return {
        "ok": True,
        "path": out_path,
        "skills": len(skills),
        "bundle_sha256": bundle["bundle_sha256"][:12],
    }


def import_genome(
    in_path: str,
    grow: Optional[integral_grow.GrowEngine] = None,
    require_redteam: bool = True,
) -> Dict[str, Any]:
    """Verify and import skills from a sealed genome bundle through full local safety gates."""
    eng = grow or integral_grow.GrowEngine()
    if not os.path.isfile(in_path):
        return {"ok": False, "error": "genome_file_missing"}
    try:
        with open(in_path, "r", encoding="utf-8") as f:
            bundle = json.load(f)
    except (OSError, json.JSONDecodeError):
        return {"ok": False, "error": "invalid_genome_json"}

    payload = bundle.get("payload")
    claimed = str(bundle.get("bundle_sha256", ""))
    if not isinstance(payload, dict) or payload.get("schema") != "integral_genome":
        return {"ok": False, "error": "invalid_genome_schema"}
    if _sha256_obj(payload) != claimed:
        return {"ok": False, "error": "bundle_integrity_mismatch"}

    imported: List[str] = []
    rejected: List[Dict[str, Any]] = []

    for item in payload.get("skills", []):
        name = str(item.get("name", ""))
        source = str(item.get("source", ""))
        exp_sha = str(item.get("sha256", ""))
        if hashlib.sha256(source.encode("utf-8")).hexdigest() != exp_sha:
            rejected.append({"name": name, "stage": "skill_sha256"})
            continue
        if require_redteam:
            rt = integral_adversary.redteam_source(source)
            if not rt.get("ok"):
                rejected.append({"name": name, "stage": "redteam", "failures": rt.get("failures", [])})
                continue
        promo = eng.propose_and_promote(name, source, origin=f"genome:{claimed[:12]}")
        if promo.get("ok"):
            imported.append(name)
        else:
            rejected.append({"name": name, "stage": promo.get("stage", "promote")})

    return {
        "ok": len(rejected) == 0,
        "imported": imported,
        "rejected": rejected,
        "bundle_sha256": claimed[:12],
    }


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_genome_test_") as td:
        src_grow = integral_grow.GrowEngine(root=os.path.join(td, "src_skills"))
        src_rsi = integral_rsi.RSIEngine(grow=src_grow, root=os.path.join(td, "src_rsi"))
        src_grow.seed_defaults()

        bundle_path = os.path.join(td, "genome.json")
        exp = export_genome(bundle_path, grow=src_grow, rsi=src_rsi, pulse_log=os.path.join(td, "pulse.jsonl"))
        if not exp.get("ok") or exp["skills"] != 2:
            return 0

        # 1. Clean import into a brand-new device state passes AST + redteam
        dst_grow = integral_grow.GrowEngine(root=os.path.join(td, "dst_skills"))
        imp = import_genome(bundle_path, grow=dst_grow, require_redteam=True)
        if not imp.get("ok") or sorted(imp["imported"]) != ["energy_estimator", "risk_ranker"]:
            return 0

        # 2. Tampered bundle is rejected immediately
        with open(bundle_path, "r", encoding="utf-8") as f:
            b = json.load(f)
        b["payload"]["pulse_entries"] = 999
        tampered = os.path.join(td, "tampered.json")
        with open(tampered, "w", encoding="utf-8") as f:
            json.dump(b, f)
        bad = import_genome(tampered, grow=dst_grow)
        if bad.get("ok") or bad.get("error") != "bundle_integrity_mismatch":
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    if len(argv) >= 3 and argv[1] == "export":
        res = export_genome(argv[2])
        print(json.dumps(res, sort_keys=True))
        return 0 if res.get("ok") else 1
    if len(argv) >= 3 and argv[1] == "import":
        res = import_genome(argv[2])
        print(json.dumps(res, sort_keys=True))
        return 0 if res.get("ok") else 1
    print(json.dumps({"ok": False, "usage": "integral_genome.py [export <out.json>|import <in.json>|--selftest]"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
