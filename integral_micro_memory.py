#!/usr/bin/env python3
"""integral_micro_memory.py — High-precision micro-fact memory for Integral (∫).

Designed to capture and recall small, exact details (pin numbers, preferences,
bolt sizes, names, ports, quirks) that coarse summaries lose:
  - Structured micro-facts: `(entity, key, value, tags, importance, pinned, source)`
  - Pure-integer hybrid recall: exact key/value + token overlap + tag + pin + recency
  - Non-destructive update history so overwritten facts are never silently lost
  - Atomic Termux-safe JSON persistence (zero external deps, zero floats)
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import time
from typing import Any, Dict, List, Set

TOKEN_RE = re.compile(r"[a-z0-9_]+")


def default_path() -> str:
    base = os.environ.get("INTEGRAL_HOME") or os.environ.get("TMPDIR") or tempfile.gettempdir()
    return os.path.join(base, "integral_micro_memory.json")


def _tokens(text: str) -> Set[str]:
    return set(TOKEN_RE.findall(str(text).lower()))


class MicroMemory:
    """Precision store for small, exact facts with conflict-preserving history."""

    def __init__(self, path: str | None = None) -> None:
        self.path = path
        self.facts: Dict[str, Dict[str, Any]] = {}
        if path and os.path.isfile(path):
            self.load()

    @staticmethod
    def _fact_id(entity: str, key: str) -> str:
        return f"{entity.strip().lower()}::{key.strip().lower()}"

    def remember(
        self,
        entity: str,
        key: str,
        value: str,
        *,
        tags: List[str] | None = None,
        importance: int = 500,
        pinned: bool = False,
        source: str = "user",
        now_s: int | None = None,
    ) -> Dict[str, Any]:
        ts = int(now_s if now_s is not None else time.time())
        fid = self._fact_id(entity, key)
        imp = max(0, min(1000, int(importance)))
        clean_tags = sorted({t.strip().lower() for t in (tags or []) if t.strip()})

        existing = self.facts.get(fid)
        if existing is not None:
            if existing["value"] != str(value):
                hist = list(existing.get("history", []))
                hist.append({"value": existing["value"], "ts": existing.get("updated_s", ts)})
                existing["history"] = hist[-10:]
            existing["value"] = str(value)
            existing["tags"] = sorted(set(existing.get("tags", [])) | set(clean_tags))
            existing["importance"] = max(int(existing.get("importance", 0)), imp)
            existing["pinned"] = bool(existing.get("pinned", False) or pinned)
            existing["updated_s"] = ts
            existing["source"] = str(source)
            rec = existing
        else:
            rec = {
                "id": fid,
                "entity": entity.strip().lower(),
                "key": key.strip().lower(),
                "value": str(value),
                "tags": clean_tags,
                "importance": imp,
                "pinned": bool(pinned),
                "source": str(source),
                "created_s": ts,
                "updated_s": ts,
                "access_count": 0,
                "history": [],
            }
            self.facts[fid] = rec

        if self.path:
            self.save()
        return {"ok": True, "fact": dict(rec)}

    def recall(self, query: str, *, entity: str | None = None, limit: int = 5) -> List[Dict[str, Any]]:
        """Rank micro-facts using pure-integer multi-signal scoring."""
        q_low = query.strip().lower()
        q_toks = _tokens(q_low)
        ent_filter = entity.strip().lower() if entity else None
        scored: List[tuple[int, Dict[str, Any]]] = []

        for rec in self.facts.values():
            if ent_filter and rec["entity"] != ent_filter:
                continue
            score = 0
            hay = f"{rec['entity']} {rec['key']} {rec['value']} {' '.join(rec['tags'])}".lower()
            h_toks = _tokens(hay)

            # Exact substring match on key or value carries highest weight.
            if q_low and (q_low == rec["key"] or q_low == rec["entity"]):
                score += 600
            elif q_low and q_low in hay:
                score += 350

            overlap = len(q_toks & h_toks)
            score += overlap * 120
            tag_hits = len(q_toks & set(rec["tags"]))
            score += tag_hits * 150

            if score == 0:
                continue

            if rec.get("pinned"):
                score += 200
            score += int(rec.get("importance", 500)) // 10
            score += min(100, int(rec.get("access_count", 0)) * 10)
            scored.append((score, rec))

        scored.sort(key=lambda item: (-item[0], -int(item[1].get("updated_s", 0))))
        results: List[Dict[str, Any]] = []
        for sc, rec in scored[: max(1, int(limit))]:
            rec["access_count"] = int(rec.get("access_count", 0)) + 1
            out = dict(rec)
            out["score"] = sc
            results.append(out)
        if self.path and results:
            self.save()
        return results

    def forget(self, entity: str, key: str) -> Dict[str, Any]:
        fid = self._fact_id(entity, key)
        if fid not in self.facts:
            return {"ok": False, "error": "not found"}
        del self.facts[fid]
        if self.path:
            self.save()
        return {"ok": True, "deleted": fid}

    def save(self) -> None:
        if not self.path:
            return
        parent = os.path.dirname(os.path.abspath(self.path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        tmp = f"{self.path}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.facts, f, ensure_ascii=False, sort_keys=True, indent=2)
        os.replace(tmp, self.path)

    def load(self) -> None:
        if not self.path:
            return
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict):
                    self.facts = data
        except (OSError, json.JSONDecodeError):
            self.facts = {}


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        p = os.path.join(tmp, "micro.json")
        mm = MicroMemory(p)
        mm.remember("esp32", "pwm_left_pin", "GPIO25", tags=["hardware", "motor"], importance=900, pinned=True, now_s=100)
        mm.remember("esp32", "pwm_right_pin", "GPIO27", tags=["hardware", "motor"], importance=900, now_s=101)
        mm.remember("chassis", "bolt_size", "M3x12mm", tags=["frame"], importance=600, now_s=102)

        # Update preserves old value in history
        mm.remember("chassis", "bolt_size", "M3x16mm", now_s=200)
        hits = mm.recall("bolt_size", entity="chassis")
        if not hits or hits[0]["value"] != "M3x16mm" or hits[0]["history"][0]["value"] != "M3x12mm":
            return 0

        # Exact recall finds tiny pin detail
        pin_hits = mm.recall("pwm_left_pin")
        if not pin_hits or pin_hits[0]["value"] != "GPIO25":
            return 0

        # Reload persistence check
        mm2 = MicroMemory(p)
        if len(mm2.facts) != 3:
            return 0
        if not mm2.forget("chassis", "bolt_size")["ok"] or len(mm2.facts) != 2:
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_micro_memory.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
