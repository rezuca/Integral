#!/usr/bin/env python3
"""integral_subbot.py — Bounded, least-privilege sub-bot spawner for Integral (∫).

Allows Integral to spawn specialized sub-bots (scout, planner, auditor, worker)
with strict capability attenuation and anti-fork-bomb limits:
  - Hard cap: MAX_SUBBOTS = 8 active sub-bots
  - Hard depth ceiling: MAX_DEPTH = 1 (sub-bots cannot spawn sub-sub-bots)
  - Explicit integer energy budget & skill allowlist per sub-bot
  - Isolated execution via `integral_grow.GrowEngine.invoke()` (`python3 -I`)
  - Instant `estop_all()` halts every active sub-bot in one call
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import secrets
import sys
import tempfile
import time
from typing import Any, Dict, List, Optional

import integral_grow

MAX_SUBBOTS = 8
MAX_DEPTH = 1
DEFAULT_SKILL_COST = 100
NAME_RE = re.compile(r"^[a-z][a-z0-9_-]{1,32}$")
VALID_ROLES = frozenset({"scout", "planner", "auditor", "worker"})


def default_root() -> str:
    base = os.environ.get("INTEGRAL_HOME") or os.path.join(tempfile.gettempdir(), "integral_state")
    return os.path.join(base, "subbots")


def _atomic_write(path: str, content: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".subbot_", dir=os.path.dirname(path))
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


class SubBotManager:
    """Least-privilege, energy-capped sub-bot coordinator."""

    def __init__(
        self,
        root: Optional[str] = None,
        grow: Optional[integral_grow.GrowEngine] = None,
    ) -> None:
        self.root = root or default_root()
        self.registry_path = os.path.join(self.root, "registry.json")
        self.grow = grow or integral_grow.GrowEngine()
        self.state: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        if os.path.isfile(self.registry_path):
            try:
                with open(self.registry_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("bots"), dict):
                    return data
            except (OSError, json.JSONDecodeError):
                pass
        return {"secret": secrets.token_hex(16), "bots": {}}

    def _save(self) -> None:
        _atomic_write(self.registry_path, json.dumps(self.state, indent=2, sort_keys=True) + "\n")

    def _sign_lease(self, name: str, role: str, depth: int, budget: int) -> str:
        msg = f"{name}|{role}|{depth}|{budget}".encode("utf-8")
        key = str(self.state.get("secret", "integral")).encode("utf-8")
        return hmac.new(key, msg, hashlib.sha256).hexdigest()[:16]

    def _active_count(self) -> int:
        return sum(1 for b in self.state["bots"].values() if b.get("status") == "active")

    def spawn(
        self,
        name: str,
        role: str = "worker",
        allowed_skills: Optional[List[str]] = None,
        energy_budget: int = 500,
        parent_depth: int = 0,
    ) -> Dict[str, Any]:
        """Spawn a new scoped sub-bot inside hard depth, count, and energy limits."""
        if not NAME_RE.match(name):
            return {"ok": False, "error": "invalid_subbot_name"}
        if role not in VALID_ROLES:
            return {"ok": False, "error": "invalid_role", "valid": sorted(VALID_ROLES)}
        new_depth = int(parent_depth) + 1
        if new_depth > MAX_DEPTH:
            return {"ok": False, "error": "max_depth_exceeded", "max_depth": MAX_DEPTH}
        if self._active_count() >= MAX_SUBBOTS:
            return {"ok": False, "error": "max_subbots_reached", "max_subbots": MAX_SUBBOTS}
        budget = max(0, int(energy_budget))
        if budget <= 0:
            return {"ok": False, "error": "invalid_budget"}
        existing = self.state["bots"].get(name)
        if existing and existing.get("status") == "active":
            return {"ok": False, "error": "subbot_already_active"}

        skills = sorted(set(str(s).strip() for s in (allowed_skills or []) if str(s).strip()))
        lease = self._sign_lease(name, role, new_depth, budget)
        meta = {
            "name": name,
            "role": role,
            "depth": new_depth,
            "status": "active",
            "allowed_skills": skills,
            "budget_total": budget,
            "budget_left": budget,
            "runs": 0,
            "wins": 0,
            "failures": 0,
            "lease": lease,
            "created_at": int(time.time()),
            "immutable_safety_wall": True,
        }
        self.state["bots"][name] = meta
        self._save()
        return {"ok": True, "subbot": meta}

    def dispatch(
        self,
        name: str,
        skill_name: str,
        payload: Dict[str, Any],
        cost: int = DEFAULT_SKILL_COST,
    ) -> Dict[str, Any]:
        """Run one allowlisted skill as `name`, deducting integer energy from its lease."""
        bot = self.state["bots"].get(name)
        if not bot:
            return {"ok": False, "error": "subbot_not_found"}
        if bot.get("status") != "active":
            return {"ok": False, "error": f"subbot_{bot.get('status')}"}
        if skill_name not in bot.get("allowed_skills", []):
            return {"ok": False, "error": "skill_not_authorized_for_subbot", "skill": skill_name}
        spend = max(1, int(cost))
        if int(bot.get("budget_left", 0)) < spend:
            bot["status"] = "exhausted"
            self._save()
            return {"ok": False, "error": "subbot_budget_exhausted"}

        bot["budget_left"] = int(bot["budget_left"]) - spend
        bot["runs"] = int(bot.get("runs", 0)) + 1
        res = self.grow.invoke(skill_name, payload)
        if res.get("ok"):
            bot["wins"] = int(bot.get("wins", 0)) + 1
        else:
            bot["failures"] = int(bot.get("failures", 0)) + 1
        if bot["budget_left"] == 0:
            bot["status"] = "exhausted"
        self._save()
        return {"ok": bool(res.get("ok")), "subbot": name, "budget_left": bot["budget_left"], "result": res}

    def retire(self, name: str) -> Dict[str, Any]:
        """Decommission a single sub-bot and free its active slot."""
        bot = self.state["bots"].get(name)
        if not bot:
            return {"ok": False, "error": "subbot_not_found"}
        bot["status"] = "retired"
        bot["budget_left"] = 0
        self._save()
        return {"ok": True, "name": name, "status": "retired"}

    def estop_all(self) -> Dict[str, Any]:
        """Immediately halt every active sub-bot and revoke remaining energy budgets."""
        stopped: List[str] = []
        for name, bot in sorted(self.state["bots"].items()):
            if bot.get("status") == "active":
                bot["status"] = "estopped"
                bot["budget_left"] = 0
                stopped.append(name)
        self._save()
        return {"ok": True, "estopped": stopped, "count": len(stopped)}

    def list_bots(self) -> List[Dict[str, Any]]:
        out: List[Dict[str, Any]] = []
        for name in sorted(self.state["bots"].keys()):
            out.append(dict(self.state["bots"][name]))
        return out


def selftest() -> int:
    with tempfile.TemporaryDirectory(prefix="integral_subbot_test_") as td:
        grow = integral_grow.GrowEngine(root=os.path.join(td, "skills"))
        grow.seed_defaults()
        mgr = SubBotManager(root=os.path.join(td, "subbots"), grow=grow)

        # 1. Spawn a scoped planner sub-bot
        sp = mgr.spawn("alpha_scout", role="planner", allowed_skills=["energy_estimator"], energy_budget=200)
        if not sp.get("ok") or sp["subbot"]["depth"] != 1:
            return 0

        # 2. Anti-fork-bomb: depth > 1 rejected
        nested = mgr.spawn("child_of_child", role="worker", allowed_skills=["energy_estimator"], energy_budget=100, parent_depth=1)
        if nested.get("ok") or nested.get("error") != "max_depth_exceeded":
            return 0

        # 3. Authorized skill executes cleanly and deducts energy
        run1 = mgr.dispatch("alpha_scout", "energy_estimator", {"steps": 2, "weight": 50, "parallel": 1}, cost=100)
        if not run1.get("ok") or run1["budget_left"] != 100 or run1["result"]["total_energy"] != 100:
            return 0

        # 4. Unauthorized skill blocked by least-privilege allowlist
        unauth = mgr.dispatch("alpha_scout", "risk_ranker", {"items": []}, cost=100)
        if unauth.get("ok") or unauth.get("error") != "skill_not_authorized_for_subbot":
            return 0

        # 5. Exhaustion auto-marks sub-bot exhausted
        run2 = mgr.dispatch("alpha_scout", "energy_estimator", {"steps": 1, "weight": 10}, cost=100)
        if not run2.get("ok") or run2["budget_left"] != 0:
            return 0
        after = mgr.dispatch("alpha_scout", "energy_estimator", {"steps": 1, "weight": 10}, cost=100)
        if after.get("ok"):
            return 0

        # 6. Global E-stop halts remaining active sub-bots
        mgr.spawn("beta_guard", role="auditor", allowed_skills=["risk_ranker"], energy_budget=300)
        est = mgr.estop_all()
        if not est.get("ok") or est["estopped"] != ["beta_guard"]:
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    mgr = SubBotManager()
    print(json.dumps({"subbots": mgr.list_bots()}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
