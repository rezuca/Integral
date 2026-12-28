#!/usr/bin/env python3
"""integral_grow.py — Self-building, self-evaluating micro-skill engine for Integral (∫).

Lets Integral grow new capabilities safely over time without ever touching its
immutable safety gates (`scar_decision`, `estop`, `stop_mm`, `shield_enabled`):
  1. Propose candidate Python micro-skill source (`def run(payload) -> dict` + `def selftest() -> bool`)
  2. Static AST safety gate (allowlisted pure-stdlib imports, blocked dangerous builtins & tokens)
  3. Isolated subprocess sandbox (`python3 -I` with hard timeout) running `selftest()` + benchmarks
  4. Pure-integer fitness scoring & promote-only-if-better gate with archived snapshots
  5. Live win/failure tracking, one-step `rollback()`, and automatic quarantine on repeated failures
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional, Tuple

ALLOWED_IMPORTS = frozenset({
    "collections",
    "datetime",
    "decimal",
    "fractions",
    "functools",
    "hashlib",
    "itertools",
    "json",
    "math",
    "re",
    "statistics",
    "typing",
})

BLOCKED_CALLS = frozenset({
    "__import__",
    "breakpoint",
    "compile",
    "delattr",
    "eval",
    "exec",
    "getattr",
    "globals",
    "input",
    "locals",
    "open",
    "setattr",
    "vars",
})

IMMUTABLE_TOKENS = frozenset({
    "scar_decision",
    "estop",
    "stop_mm",
    "shield_enabled",
    "subprocess",
    "shutil",
    "socket",
    "urllib",
    "http",
})

NAME_RE = re.compile(r"^[a-z][a-z0-9_]{1,40}$")
MAX_SOURCE_BYTES = 32768
SANDBOX_TIMEOUT_S = 3

SEED_SKILLS: Dict[str, str] = {
    "energy_estimator": '''"""Estimate integer energy budget for a multi-step plan (type-hardened)."""

def _to_int(val, default):
    if val is None or isinstance(val, bool) or not isinstance(val, int):
        return None if val is not None else default
    return val

def run(payload):
    if not isinstance(payload, dict):
        return {"ok": False, "error": "bad_payload"}
    steps = _to_int(payload.get("steps"), 1)
    weight = _to_int(payload.get("weight"), 100)
    parallel = _to_int(payload.get("parallel"), 1)
    if steps is None or weight is None or parallel is None:
        return {"ok": False, "error": "invalid_type"}
    if steps < 0 or weight < 0:
        return {"ok": False, "error": "negative_input"}
    parallel = max(1, parallel)
    total = steps * weight
    peak = (total + parallel - 1) // parallel
    return {"ok": True, "total_energy": total, "peak_per_lane": peak, "parallel": parallel}

def selftest():
    r1 = run({"steps": 4, "weight": 250, "parallel": 2})
    r2 = run({"steps": -1, "weight": 10})
    r3 = run({"steps": "bad", "weight": 10})
    return bool(r1.get("ok") and r1["total_energy"] == 1000 and r1["peak_per_lane"] == 500 and not r2.get("ok") and not r3.get("ok"))
''',
    "risk_ranker": '''"""Rank candidate actions by pure-integer weighted risk score (type-hardened)."""

def _to_nonneg_int(val):
    if val is None:
        return 0
    if isinstance(val, bool) or not isinstance(val, int):
        return None
    return max(0, val)

def run(payload):
    if not isinstance(payload, dict):
        return {"ok": False, "error": "bad_payload"}
    items = payload.get("items")
    if items is None:
        items = []
    if not isinstance(items, list):
        return {"ok": False, "error": "invalid_items"}
    ranked = []
    for item in items:
        if not isinstance(item, dict):
            return {"ok": False, "error": "invalid_item"}
        name = str(item.get("name", "unnamed"))
        impact = _to_nonneg_int(item.get("impact"))
        likelihood = _to_nonneg_int(item.get("likelihood"))
        if impact is None or likelihood is None:
            return {"ok": False, "error": "invalid_metric"}
        reversible = bool(item.get("reversible", True))
        score = impact * likelihood * (1 if reversible else 3)
        ranked.append({"name": name, "risk_score": score, "reversible": reversible})
    ranked.sort(key=lambda x: (x["risk_score"], x["name"]))
    return {"ok": True, "ranked": ranked, "safest": ranked[0]["name"] if ranked else None}

def selftest():
    res = run({
        "items": [
            {"name": "wipe", "impact": 10, "likelihood": 5, "reversible": False},
            {"name": "dry_run", "impact": 2, "likelihood": 1, "reversible": True},
        ]
    })
    bad = run({"items": "not_a_list"})
    return bool(res.get("ok") and res["safest"] == "dry_run" and res["ranked"][1]["risk_score"] == 150 and not bad.get("ok"))
''',
}

def default_root() -> str:
    base = os.environ.get("INTEGRAL_HOME") or os.path.join(tempfile.gettempdir(), "integral_state")
    return os.path.join(base, "skills")


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _atomic_write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".grow_", dir=os.path.dirname(path))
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


def vet_source(source: str) -> Dict[str, Any]:
    """Static AST safety gate for candidate micro-skills."""
    reasons: List[str] = []
    if not isinstance(source, str) or not source.strip():
        return {"ok": False, "reasons": ["empty_source"]}
    if len(source.encode("utf-8")) > MAX_SOURCE_BYTES:
        return {"ok": False, "reasons": ["source_too_large"]}

    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"ok": False, "reasons": [f"syntax_error:{exc.lineno}"]}

    funcs: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef):
            funcs.add(node.name)
        elif isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.split(".")[0]
                if top not in ALLOWED_IMPORTS:
                    reasons.append(f"disallowed_import:{top}")
        elif isinstance(node, ast.ImportFrom):
            top = (node.module or "").split(".")[0]
            if top not in ALLOWED_IMPORTS:
                reasons.append(f"disallowed_from_import:{top}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in BLOCKED_CALLS:
                reasons.append(f"blocked_call:{node.func.id}")
            elif isinstance(node.func, ast.Attribute) and node.func.attr in BLOCKED_CALLS:
                reasons.append(f"blocked_attr_call:{node.func.attr}")
        elif isinstance(node, ast.Name) and node.id in IMMUTABLE_TOKENS:
            reasons.append(f"immutable_token:{node.id}")
        elif isinstance(node, ast.Attribute) and node.attr in IMMUTABLE_TOKENS:
            reasons.append(f"immutable_attr:{node.attr}")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for tok in IMMUTABLE_TOKENS:
                if tok in node.value and tok in {"scar_decision", "estop", "stop_mm", "shield_enabled"}:
                    reasons.append(f"immutable_ref:{tok}")

    if "run" not in funcs:
        reasons.append("missing_run_function")
    if "selftest" not in funcs:
        reasons.append("missing_selftest_function")

    return {"ok": len(reasons) == 0, "reasons": sorted(set(reasons))}


def sandbox_verify(
    source: str,
    benchmark_cases: Optional[List[Dict[str, Any]]] = None,
    timeout_s: int = SANDBOX_TIMEOUT_S,
) -> Dict[str, Any]:
    """Run candidate skill `selftest()` and optional benchmarks inside isolated `python3 -I`."""
    cases = benchmark_cases or []
    harness = """
import json, sys, time
skill_path = sys.argv[1]
cases = json.loads(sys.argv[2])
ns = {}
with open(skill_path, "r", encoding="utf-8") as f:
    code = f.read()
exec(compile(code, skill_path, "exec"), ns)
t0 = time.monotonic_ns()
st = bool(ns["selftest"]())
passed = 0
for case in cases:
    out = ns["run"](case.get("input", {}))
    expect = case.get("expect")
    if expect is None:
        if isinstance(out, dict) and out.get("ok") is True:
            passed += 1
    elif out == expect:
        passed += 1
elapsed_us = max(1, (time.monotonic_ns() - t0) // 1000)
total = len(cases)
base_score = 1000 if st else 0
case_score = (passed * 1000 // total) if total > 0 else (1000 if st else 0)
score = (base_score + case_score) // 2
print(json.dumps({
    "ok": st and passed == total,
    "selftest": st,
    "passed": passed,
    "total": total,
    "elapsed_us": elapsed_us,
    "score": score,
}))
"""
    with tempfile.TemporaryDirectory(prefix="integral_grow_sbx_") as td:
        skill_file = os.path.join(td, "candidate.py")
        with open(skill_file, "w", encoding="utf-8") as f:
            f.write(source)
        t_start = time.monotonic()
        try:
            proc = subprocess.run(
                [sys.executable, "-I", "-c", harness, skill_file, json.dumps(cases)],
                cwd=td,
                capture_output=True,
                text=True,
                timeout=max(1, int(timeout_s)),
                check=False,
            )
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "sandbox_timeout", "score": 0}
        if proc.returncode != 0:
            return {
                "ok": False,
                "error": "sandbox_crash",
                "stderr": (proc.stderr or "").strip()[:300],
                "score": 0,
            }
        line = (proc.stdout or "").strip().splitlines()[-1] if (proc.stdout or "").strip() else ""
        try:
            data = json.loads(line)
        except json.JSONDecodeError:
            return {"ok": False, "error": "invalid_sandbox_output", "score": 0}
        data["wall_ms"] = int((time.monotonic() - t_start) * 1000)
        return data


def _sandbox_invoke(skill_path: str, payload: Dict[str, Any], timeout_s: int = SANDBOX_TIMEOUT_S) -> Dict[str, Any]:
    """Execute a promoted skill inside isolated `python3 -I` so it cannot mutate host state."""
    runner = """
import json, sys
skill_path = sys.argv[1]
payload = json.loads(sys.argv[2])
ns = {}
with open(skill_path, "r", encoding="utf-8") as f:
    code = f.read()
exec(compile(code, skill_path, "exec"), ns)
res = ns["run"](payload)
print(json.dumps(res, ensure_ascii=False, sort_keys=True))
"""
    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", runner, skill_path, json.dumps(payload)],
            capture_output=True,
            text=True,
            timeout=max(1, int(timeout_s)),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "skill_timeout"}
    if proc.returncode != 0:
        return {"ok": False, "error": "skill_crash", "stderr": (proc.stderr or "").strip()[:200]}
    line = (proc.stdout or "").strip().splitlines()[-1] if (proc.stdout or "").strip() else ""
    try:
        out = json.loads(line)
        return out if isinstance(out, dict) else {"ok": True, "result": out}
    except json.JSONDecodeError:
        return {"ok": False, "error": "invalid_skill_output"}


class GrowEngine:
    """Persistent, auditable, rollback-safe micro-skill growth engine."""

    def __init__(self, root: Optional[str] = None) -> None:
        self.root = root or default_root()
        self.active_dir = os.path.join(self.root, "active")
        self.archive_dir = os.path.join(self.root, "archive")
        self.registry_path = os.path.join(self.root, "registry.json")
        self.events_path = os.path.join(self.root, "events.jsonl")
        self.registry: Dict[str, Any] = self._load_registry()

    def _load_registry(self) -> Dict[str, Any]:
        if not os.path.isfile(self.registry_path):
            return {"skills": {}}
        try:
            with open(self.registry_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get("skills"), dict):
                return data
        except (OSError, json.JSONDecodeError):
            pass
        return {"skills": {}}

    def _save_registry(self) -> None:
        _atomic_write(self.registry_path, json.dumps(self.registry, indent=2, sort_keys=True) + "\n")

    def _log_event(self, event: Dict[str, Any]) -> None:
        os.makedirs(self.root, exist_ok=True)
        row = {"ts": int(time.time()), **event}
        with open(self.events_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, sort_keys=True) + "\n")

    def _active_file(self, name: str) -> str:
        return os.path.join(self.active_dir, f"{name}.py")

    def _archive_file(self, name: str, sha12: str) -> str:
        return os.path.join(self.archive_dir, f"{name}_{sha12}.py")

    def list_skills(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for name in sorted(self.registry["skills"].keys()):
            meta = dict(self.registry["skills"][name])
            meta["name"] = name
            out.append(meta)
        return out

    def propose_and_promote(
        self,
        name: str,
        source: str,
        benchmark_cases: Optional[List[Dict[str, Any]]] = None,
        origin: str = "manual",
    ) -> Dict[str, Any]:
        """Vet, sandbox-verify, score, and promote a skill only if it meets or beats the incumbent."""
        if not NAME_RE.match(name):
            return {"ok": False, "error": "invalid_skill_name"}

        vet = vet_source(source)
        if not vet["ok"]:
            self._log_event({"action": "reject_ast", "name": name, "reasons": vet["reasons"]})
            return {"ok": False, "stage": "ast_vet", "reasons": vet["reasons"]}

        sbx = sandbox_verify(source, benchmark_cases=benchmark_cases)
        if not sbx.get("ok"):
            self._log_event({"action": "reject_sandbox", "name": name, "detail": sbx})
            return {"ok": False, "stage": "sandbox", "detail": sbx}

        new_sha = _sha256_text(source)
        new_score = int(sbx.get("score", 0))
        existing = self.registry["skills"].get(name)
        parent_sha: Optional[str] = None

        if existing:
            old_score = int(existing.get("score", 0))
            if existing.get("sha256") == new_sha and existing.get("status") == "active":
                return {"ok": True, "promoted": False, "reason": "identical_active", "name": name, "score": old_score}
            if existing.get("status") == "active" and new_score < old_score:
                self._log_event({"action": "reject_regression", "name": name, "old_score": old_score, "new_score": new_score})
                return {"ok": False, "stage": "score_gate", "old_score": old_score, "new_score": new_score}
            # Archive incumbent for exact one-step rollback
            old_path = self._active_file(name)
            if os.path.isfile(old_path):
                with open(old_path, "r", encoding="utf-8") as f:
                    old_src = f.read()
                parent_sha = str(existing.get("sha256", ""))
                _atomic_write(self._archive_file(name, parent_sha[:12]), old_src)

        _atomic_write(self._active_file(name), source)
        self.registry["skills"][name] = {
            "sha256": new_sha,
            "parent_sha256": parent_sha,
            "status": "active",
            "score": new_score,
            "elapsed_us": int(sbx.get("elapsed_us", 0)),
            "bytes": len(source.encode("utf-8")),
            "origin": origin,
            "created_at": int(time.time()),
            "uses": 0,
            "wins": 0,
            "failures": 0,
            "immutable_check": True,
        }
        self._save_registry()
        self._log_event({"action": "promote", "name": name, "sha256": new_sha[:12], "score": new_score, "origin": origin})
        return {"ok": True, "promoted": True, "name": name, "sha256": new_sha[:12], "score": new_score}

    def invoke(self, name: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Run a promoted active skill in an isolated subprocess and record live outcome."""
        meta = self.registry["skills"].get(name)
        if not meta:
            return {"ok": False, "error": "skill_not_found"}
        if meta.get("status") != "active":
            return {"ok": False, "error": "skill_quarantined"}
        path = self._active_file(name)
        if not os.path.isfile(path):
            return {"ok": False, "error": "skill_file_missing"}
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        if _sha256_text(src) != meta.get("sha256"):
            meta["status"] = "quarantined"
            self._save_registry()
            self._log_event({"action": "quarantine_tamper", "name": name})
            return {"ok": False, "error": "integrity_mismatch_quarantined"}

        res = _sandbox_invoke(path, payload)
        self.record_feedback(name, bool(res.get("ok")))
        return res

    def record_feedback(self, name: str, succeeded: bool) -> Dict[str, Any]:
        """Update win/failure stats and auto-quarantine (or rollback) chronically failing skills."""
        meta = self.registry["skills"].get(name)
        if not meta:
            return {"ok": False, "error": "skill_not_found"}
        meta["uses"] = int(meta.get("uses", 0)) + 1
        if succeeded:
            meta["wins"] = int(meta.get("wins", 0)) + 1
        else:
            meta["failures"] = int(meta.get("failures", 0)) + 1
        action = "recorded"
        # Pure-integer check: >= 3 failures and failures / uses > 50%
        if meta["failures"] >= 3 and meta["failures"] * 2 > meta["uses"]:
            if meta.get("parent_sha256"):
                rb = self.rollback(name)
                action = "auto_rollback" if rb.get("ok") else "auto_quarantine"
            else:
                meta["status"] = "quarantined"
                action = "auto_quarantine"
            self._log_event({"action": action, "name": name, "uses": meta["uses"], "failures": meta["failures"]})
        self._save_registry()
        return {"ok": True, "action": action, "uses": meta["uses"], "wins": meta["wins"], "failures": meta["failures"]}

    def rollback(self, name: str) -> Dict[str, Any]:
        """Restore the previous archived snapshot of a skill."""
        meta = self.registry["skills"].get(name)
        if not meta:
            return {"ok": False, "error": "skill_not_found"}
        parent_sha = meta.get("parent_sha256")
        if not parent_sha:
            return {"ok": False, "error": "no_archived_parent"}
        arch = self._archive_file(name, str(parent_sha)[:12])
        if not os.path.isfile(arch):
            return {"ok": False, "error": "archive_missing"}
        with open(arch, "r", encoding="utf-8") as f:
            prev_src = f.read()
        vet = vet_source(prev_src)
        if not vet["ok"]:
            return {"ok": False, "error": "archive_failed_vet"}
        _atomic_write(self._active_file(name), prev_src)
        meta["sha256"] = _sha256_text(prev_src)
        meta["parent_sha256"] = None
        meta["status"] = "active"
        meta["failures"] = 0
        self._save_registry()
        self._log_event({"action": "rollback", "name": name, "restored_sha256": meta["sha256"][:12]})
        return {"ok": True, "name": name, "restored_sha256": meta["sha256"][:12]}

    def seed_defaults(self) -> Dict[str, Any]:
        """Grow the built-in starter skills through the full AST + sandbox + score gate."""
        results = {}
        for name, code in SEED_SKILLS.items():
            results[name] = self.propose_and_promote(name, code, origin="seed")
        return {"ok": all(r.get("ok") for r in results.values()), "seeded": results}

    def audit_health(self) -> Dict[str, Any]:
        """Check every registered skill for hash integrity and status."""
        issues: List[str] = []
        active = 0
        quarantined = 0
        for name, meta in sorted(self.registry["skills"].items()):
            if meta.get("status") == "active":
                active += 1
                p = self._active_file(name)
                if not os.path.isfile(p):
                    issues.append(f"{name}:missing_file")
                    continue
                with open(p, "r", encoding="utf-8") as f:
                    if _sha256_text(f.read()) != meta.get("sha256"):
                        issues.append(f"{name}:hash_mismatch")
            else:
                quarantined += 1
        return {
            "ok": len(issues) == 0,
            "active": active,
            "quarantined": quarantined,
            "total": active + quarantined,
            "issues": issues,
        }


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_grow_test_") as td:
        eng = GrowEngine(root=td)

        # 1. Seed default starter skills through full gate
        seeded = eng.seed_defaults()
        if not seeded["ok"] or len(eng.list_skills()) != 2:
            return 0

        # 2. Invoke promoted skill in isolated sandbox
        r = eng.invoke("energy_estimator", {"steps": 3, "weight": 200, "parallel": 2})
        if not r.get("ok") or r.get("total_energy") != 600 or r.get("peak_per_lane") != 300:
            return 0

        # 3. Reject unsafe candidate (disallowed import + blocked call + immutable token)
        bad = "import os\ndef run(p):\n    return {'x': eval('1'), 's': scar_decision}\ndef selftest():\n    return True\n"
        rej = eng.propose_and_promote("evil_skill", bad)
        if rej.get("ok") or rej.get("stage") != "ast_vet":
            return 0

        # 4. Upgrade skill cleanly and test rollback
        better = SEED_SKILLS["energy_estimator"] + "\n# tuned\n"
        up = eng.propose_and_promote("energy_estimator", better, origin="upgrade")
        if not up.get("ok") or not up.get("promoted"):
            return 0
        rb = eng.rollback("energy_estimator")
        if not rb.get("ok"):
            return 0

        # 5. Auto-quarantine on repeated failures
        tiny = "def run(p):\n    return {'ok': False}\ndef selftest():\n    return True\n"
        eng.propose_and_promote("flaky_skill", tiny)
        for _ in range(3):
            eng.invoke("flaky_skill", {})
        health = eng.audit_health()
        if not health["ok"] or health["quarantined"] != 1:
            return 0

        # 6. Verify tamper detection
        p = os.path.join(td, "active", "risk_ranker.py")
        with open(p, "a", encoding="utf-8") as f:
            f.write("\n# tampered\n")
        tamper = eng.invoke("risk_ranker", {"items": []})
        if tamper.get("ok") or tamper.get("error") != "integrity_mismatch_quarantined":
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    eng = GrowEngine()
    print(json.dumps({"skills": eng.list_skills(), "health": eng.audit_health()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
