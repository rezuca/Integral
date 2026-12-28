#!/usr/bin/env python3
"""integral_rsi.py — Bounded Recursive Self-Improvement (RSI) loop for Integral (∫).

Runs multi-generation closed-loop improvement over promoted `integral_grow` skills:
  1. Measures the incumbent champion via AST vetting + isolated `python3 -I` sandbox
  2. Generates safe AST-level candidate variants from the champion (`run()` only; `selftest()` frozen)
  3. Races variants against the champion using pure-integer composite fitness
     (100% correctness required, then speed + compact size tie-breakers)
  4. Promotes only strictly better variants (preserving parent archive for rollback)
  5. Meta-adapts its own search budget (`mutations_per_gen` clamped to [2, 8]) from yield

Safety wall: RSI never modifies `integral_rsi.py`, `integral_grow.py`, `integral_shield.py`,
`integral_policy.py`, or immutable gates (`scar_decision`, `estop`, `stop_mm`, `shield_enabled`).
"""

from __future__ import annotations

import ast
import copy
import hashlib
import json
import os
import random
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

import integral_grow

MUTATION_MIN = 2
MUTATION_MAX = 8
MAX_GENS = 10

DEFAULT_BENCHMARKS: Dict[str, List[Dict[str, Any]]] = {
    "energy_estimator": [
        {"input": {"steps": 4, "weight": 250, "parallel": 2}, "expect": {"ok": True, "total_energy": 1000, "peak_per_lane": 500, "parallel": 2}},
        {"input": {"steps": 5, "weight": 120, "parallel": 2}, "expect": {"ok": True, "total_energy": 600, "peak_per_lane": 300, "parallel": 2}},
        {"input": {"steps": 0, "weight": 90, "parallel": 1}, "expect": {"ok": True, "total_energy": 0, "peak_per_lane": 0, "parallel": 1}},
        {"input": {"steps": -2, "weight": 50, "parallel": 1}, "expect": {"ok": False, "error": "negative_input"}},
    ],
    "risk_ranker": [
        {
            "input": {"items": [
                {"name": "wipe", "impact": 10, "likelihood": 5, "reversible": False},
                {"name": "dry_run", "impact": 2, "likelihood": 1, "reversible": True},
            ]},
            "expect": {
                "ok": True,
                "ranked": [
                    {"name": "dry_run", "risk_score": 2, "reversible": True},
                    {"name": "wipe", "risk_score": 150, "reversible": False},
                ],
                "safest": "dry_run",
            },
        },
        {
            "input": {"items": []},
            "expect": {"ok": True, "ranked": [], "safest": None},
        },
    ],
}


def default_root() -> str:
    base = os.environ.get("INTEGRAL_HOME") or os.path.join(tempfile.gettempdir(), "integral_state")
    return os.path.join(base, "rsi")


def _sha12(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def _atomic_write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".rsi_", dir=os.path.dirname(path))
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


class _RunBodyOptimizer(ast.NodeTransformer):
    """Safe algebraic simplifier & dead-pass trimmer applied strictly inside `run()`."""

    def __init__(self, strip_pass: bool = True, fold_const: bool = True) -> None:
        self.strip_pass = strip_pass
        self.fold_const = fold_const
        self.changed = False

    def visit_Pass(self, node: ast.Pass) -> Any:
        if self.strip_pass:
            self.changed = True
            return None
        return node

    def visit_BinOp(self, node: ast.BinOp) -> Any:
        node = self.generic_visit(node)
        if not self.fold_const:
            return node
        # Identity simplifications on integer arithmetic
        if isinstance(node.op, ast.Add):
            if isinstance(node.right, ast.Constant) and type(node.right.value) is int and node.right.value == 0:
                self.changed = True
                return node.left
            if isinstance(node.left, ast.Constant) and type(node.left.value) is int and node.left.value == 0:
                self.changed = True
                return node.right
        if isinstance(node.op, ast.Mult):
            if isinstance(node.right, ast.Constant) and type(node.right.value) is int and node.right.value == 1:
                self.changed = True
                return node.left
            if isinstance(node.left, ast.Constant) and type(node.left.value) is int and node.left.value == 1:
                self.changed = True
                return node.right
        # Pure integer constant folding
        if (
            isinstance(node.left, ast.Constant)
            and isinstance(node.right, ast.Constant)
            and type(node.left.value) is int
            and type(node.right.value) is int
        ):
            lv, rv = node.left.value, node.right.value
            val: Optional[int] = None
            if isinstance(node.op, ast.Add):
                val = lv + rv
            elif isinstance(node.op, ast.Sub):
                val = lv - rv
            elif isinstance(node.op, ast.Mult) and abs(lv) <= 10000 and abs(rv) <= 10000:
                val = lv * rv
            elif isinstance(node.op, ast.FloorDiv) and rv != 0:
                val = lv // rv
            if val is not None:
                self.changed = True
                return ast.copy_location(ast.Constant(value=val), node)
        return node


class _DropDocstringTransformer(ast.NodeTransformer):
    """Removes redundant module/function docstrings to compact AST footprint."""

    def __init__(self) -> None:
        self.changed = False

    def _strip(self, body: List[ast.stmt]) -> List[ast.stmt]:
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
            and len(body) > 1
        ):
            self.changed = True
            return body[1:]
        return body

    def visit_Module(self, node: ast.Module) -> ast.Module:
        node.body = self._strip(node.body)
        return self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> ast.FunctionDef:
        if node.name == "run":
            node.body = self._strip(node.body)
        return self.generic_visit(node)


def _strip_comments_and_blank_lines(source: str) -> str:
    lines = [ln.rstrip() for ln in source.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    return "\n".join(lines) + "\n"


def mutate_variants(source: str, count: int, seed: int) -> List[Dict[str, str]]:
    """Generate up to `count` safe deterministic candidate variants of `source`."""
    rng = random.Random(seed)
    candidates: List[Dict[str, str]] = []
    seen = {_sha12(source)}

    def _push(label: str, code: str) -> None:
        h = _sha12(code)
        if h not in seen:
            seen.add(h)
            candidates.append({"mutation": label, "source": code})

    # 1. Algebraic simplification & dead-pass cleanup strictly inside `run()`
    try:
        tree = ast.parse(source)
        opt = _RunBodyOptimizer(strip_pass=True, fold_const=True)
        new_tree = copy.deepcopy(tree)
        for stmt in new_tree.body:
            if isinstance(stmt, ast.FunctionDef) and stmt.name == "run":
                opt.visit(stmt)
                if not stmt.body:
                    stmt.body = [ast.Pass()]
        if opt.changed:
            ast.fix_missing_locations(new_tree)
            _push("ast_simplify_run", ast.unparse(new_tree) + "\n")
    except SyntaxError:
        return []

    # 2. Comment / blank-line compaction
    compact = _strip_comments_and_blank_lines(source)
    _push("strip_comments", compact)

    # 3. Docstring compaction
    try:
        tree2 = ast.parse(source)
        dd = _DropDocstringTransformer()
        dd.visit(tree2)
        if dd.changed:
            ast.fix_missing_locations(tree2)
            _push("compact_docstrings", ast.unparse(tree2) + "\n")
    except SyntaxError:
        pass

    # 4. Combined AST simplify + unparse compaction
    try:
        tree3 = ast.parse(compact)
        opt3 = _RunBodyOptimizer(strip_pass=True, fold_const=True)
        dd3 = _DropDocstringTransformer()
        dd3.visit(tree3)
        for stmt in tree3.body:
            if isinstance(stmt, ast.FunctionDef) and stmt.name == "run":
                opt3.visit(stmt)
                if not stmt.body:
                    stmt.body = [ast.Pass()]
        if opt3.changed or dd3.changed:
            ast.fix_missing_locations(tree3)
            _push("ast_compact_and_simplify", ast.unparse(tree3) + "\n")
    except SyntaxError:
        pass

    # 5. Deterministic shuffled AST unparse fallback (exercises exploration cleanly)
    try:
        tree4 = ast.parse(source)
        _push("canonical_unparse", ast.unparse(tree4) + "\n")
    except SyntaxError:
        pass

    rng.shuffle(candidates)
    return candidates[: max(1, count)]


def score_candidate(source: str, bench_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Vet, sandbox-benchmark, and compute pure-integer composite fitness."""
    vet = integral_grow.vet_source(source)
    if not vet["ok"]:
        return {"ok": False, "stage": "ast_vet", "fitness": 0, "reasons": vet["reasons"]}

    sbx = integral_grow.sandbox_verify(source, benchmark_cases=bench_cases)
    if not sbx.get("ok"):
        return {"ok": False, "stage": "sandbox", "fitness": 0, "detail": sbx}

    correctness = int(sbx.get("score", 0))  # 0..1000
    elapsed_us = max(1, int(sbx.get("elapsed_us", 1000)))
    byte_size = max(1, len(source.encode("utf-8")))

    # Pure-integer tie-breaker bonus (0..200): smaller + faster ranks higher once 100% correct.
    size_bonus = max(0, 100 - (byte_size // 25))
    speed_bonus = max(0, 100 - (elapsed_us // 200))
    fitness = correctness + size_bonus + speed_bonus if correctness == 1000 else correctness
    return {
        "ok": True,
        "correctness": correctness,
        "elapsed_us": elapsed_us,
        "bytes": byte_size,
        "fitness": fitness,
        "passed": int(sbx.get("passed", 0)),
        "total": int(sbx.get("total", 0)),
    }


class RSIEngine:
    """Persistent, meta-adaptive, safety-walled Recursive Self-Improvement controller."""

    def __init__(self, grow: Optional[integral_grow.GrowEngine] = None, root: Optional[str] = None) -> None:
        self.grow = grow or integral_grow.GrowEngine()
        self.root = root or default_root()
        self.meta_path = os.path.join(self.root, "meta.json")
        self.lineage_path = os.path.join(self.root, "lineage.jsonl")
        self.meta: Dict[str, Any] = self._load_meta()

    def _load_meta(self) -> Dict[str, Any]:
        if os.path.isfile(self.meta_path):
            try:
                with open(self.meta_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    return data
            except (OSError, json.JSONDecodeError):
                pass
        return {
            "mutations_per_gen": 4,
            "stagnation_count": 0,
            "generations_total": 0,
            "promotions_total": 0,
            "immutable_safety_wall": True,
        }

    def _save_meta(self) -> None:
        _atomic_write(self.meta_path, json.dumps(self.meta, indent=2, sort_keys=True) + "\n")

    def _log_lineage(self, row: Dict[str, Any]) -> None:
        os.makedirs(self.root, exist_ok=True)
        entry = {"ts": int(time.time()), **row}
        with open(self.lineage_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, sort_keys=True) + "\n")

    def run_cycle(
        self,
        skill_name: str,
        bench_cases: Optional[List[Dict[str, Any]]] = None,
        generations: int = 3,
        seed: int = 42,
    ) -> Dict[str, Any]:
        """Execute `generations` recursive self-improvement rounds on `skill_name`."""
        meta = self.grow.registry["skills"].get(skill_name)
        if not meta or meta.get("status") != "active":
            return {"ok": False, "error": "active_skill_not_found", "skill": skill_name}

        cases = bench_cases if bench_cases is not None else DEFAULT_BENCHMARKS.get(skill_name, [])
        if not cases:
            return {"ok": False, "error": "no_benchmark_cases", "skill": skill_name}

        skill_path = os.path.join(self.grow.active_dir, f"{skill_name}.py")
        with open(skill_path, "r", encoding="utf-8") as f:
            champion_src = f.read()

        champ_eval = score_candidate(champion_src, cases)
        if not champ_eval.get("ok"):
            return {"ok": False, "error": "incumbent_failed_baseline", "detail": champ_eval}

        start_fitness = int(champ_eval["fitness"])
        gens = max(1, min(MAX_GENS, int(generations)))
        history: List[Dict[str, Any]] = []
        promoted_count = 0

        for g in range(1, gens + 1):
            budget = int(self.meta.get("mutations_per_gen", 4))
            variants = mutate_variants(champion_src, count=budget, seed=seed + g * 31)
            best_var: Optional[Dict[str, Any]] = None
            best_eval: Optional[Dict[str, Any]] = None
            evaluated = 0

            for var in variants:
                ev = score_candidate(var["source"], cases)
                evaluated += 1
                if not ev.get("ok") or int(ev["correctness"]) != 1000:
                    continue
                if int(ev["fitness"]) > int(champ_eval["fitness"]) and (
                    best_eval is None or int(ev["fitness"]) > int(best_eval["fitness"])
                ):
                    best_var = var
                    best_eval = ev

            self.meta["generations_total"] = int(self.meta.get("generations_total", 0)) + 1
            gen_record: Dict[str, Any] = {
                "skill": skill_name,
                "generation": g,
                "budget": budget,
                "evaluated": evaluated,
                "baseline_fitness": int(champ_eval["fitness"]),
                "promoted": False,
            }

            if best_var is not None and best_eval is not None:
                promo = self.grow.propose_and_promote(
                    skill_name,
                    best_var["source"],
                    benchmark_cases=cases,
                    origin=f"rsi:{best_var['mutation']}",
                )
                if promo.get("ok") and promo.get("promoted"):
                    champion_src = best_var["source"]
                    champ_eval = best_eval
                    promoted_count += 1
                    self.meta["promotions_total"] = int(self.meta.get("promotions_total", 0)) + 1
                    self.meta["stagnation_count"] = 0
                    # Meta-RSI: tighten budget when winning steadily
                    self.meta["mutations_per_gen"] = max(MUTATION_MIN, budget - 1)
                    gen_record.update({
                        "promoted": True,
                        "mutation": best_var["mutation"],
                        "new_fitness": int(best_eval["fitness"]),
                        "new_bytes": int(best_eval["bytes"]),
                        "sha12": promo.get("sha256"),
                    })
                else:
                    self.meta["stagnation_count"] = int(self.meta.get("stagnation_count", 0)) + 1
                    self.meta["mutations_per_gen"] = min(MUTATION_MAX, budget + 1)
            else:
                self.meta["stagnation_count"] = int(self.meta.get("stagnation_count", 0)) + 1
                # Meta-RSI: widen search budget when stagnating
                self.meta["mutations_per_gen"] = min(MUTATION_MAX, budget + 1)

            self._log_lineage(gen_record)
            history.append(gen_record)

        self._save_meta()
        return {
            "ok": True,
            "skill": skill_name,
            "generations": gens,
            "promotions": promoted_count,
            "start_fitness": start_fitness,
            "end_fitness": int(champ_eval["fitness"]),
            "fitness_gain": int(champ_eval["fitness"]) - start_fitness,
            "meta": dict(self.meta),
            "history": history,
        }

    def status(self, tail: int = 10) -> Dict[str, Any]:
        recent: List[Dict[str, Any]] = []
        if os.path.isfile(self.lineage_path):
            with open(self.lineage_path, "r", encoding="utf-8") as f:
                lines = [ln.strip() for ln in f if ln.strip()]
            for ln in lines[-max(1, tail):]:
                try:
                    recent.append(json.loads(ln))
                except json.JSONDecodeError:
                    pass
        return {"ok": True, "meta": dict(self.meta), "recent_lineage": recent}


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_rsi_test_") as td:
        grow = integral_grow.GrowEngine(root=os.path.join(td, "skills"))
        rsi = RSIEngine(grow=grow, root=os.path.join(td, "rsi"))

        # Deliberately suboptimal (redundant ops, pass, verbose comments/docstring) skill
        bloated = '''"""Verbose energy estimator with redundant arithmetic and comments."""

# Redundant comment line 1
# Redundant comment line 2

def run(payload):
    """Compute energy with unnecessary identity ops."""
    pass
    steps = int(payload.get("steps", 1))
    weight = int(payload.get("weight", 100))
    parallel = max(1, int(payload.get("parallel", 1)))
    if steps < 0 or weight < 0:
        return {"ok": False, "error": "negative_input"}
    total = (steps * 1) * (weight + 0) + (2 * 0)
    peak = (total + parallel - 1) // parallel
    return {"ok": True, "total_energy": total, "peak_per_lane": peak, "parallel": parallel}

def selftest():
    r1 = run({"steps": 4, "weight": 250, "parallel": 2})
    r2 = run({"steps": -1, "weight": 10})
    return bool(r1.get("ok") and r1["total_energy"] == 1000 and r1["peak_per_lane"] == 500 and not r2.get("ok"))
'''
        p = grow.propose_and_promote("energy_estimator", bloated, benchmark_cases=DEFAULT_BENCHMARKS["energy_estimator"])
        if not p.get("ok"):
            return 0

        res = rsi.run_cycle("energy_estimator", generations=3, seed=7)
        if not res.get("ok") or res["promotions"] < 1 or res["fitness_gain"] <= 0:
            return 0

        # Ensure rollback still works cleanly after RSI promotion
        rb = grow.rollback("energy_estimator")
        if not rb.get("ok"):
            return 0

        # Ensure meta-state persisted
        st = rsi.status()
        if not st.get("ok") or st["meta"]["generations_total"] != 3 or not st["recent_lineage"]:
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    rsi = RSIEngine()
    print(json.dumps(rsi.status(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
