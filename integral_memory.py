#!/usr/bin/env python3
"""integral_memory.py — Deduplication, TTL, recall, forget, pinning, and rollup for Mneme."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
import tempfile
import time
from typing import Any, Dict, List


def content_hash(text: str) -> str:
    norm = " ".join(text.strip().lower().split())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def extract_entities(text: str) -> List[str]:
    """Lightweight heuristic extractor for capitalized/project tokens."""
    found = re.findall(r"\b[A-Z][a-zA-Z0-9_]{2,}\b", text)
    seen = set()
    out: List[str] = []
    for tok in found:
        if tok not in seen:
            seen.add(tok)
            out.append(tok)
    return out


class MemoryStore:
    """Zero-dependency local memory layer mirroring Mneme semantics."""

    def __init__(self, path: str) -> None:
        self.path = path

    def _load(self) -> List[Dict[str, Any]]:
        if not os.path.isfile(self.path):
            return []
        out: List[Dict[str, Any]] = []
        with open(self.path, "r", encoding="utf-8") as fh:
            for ln in fh:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    out.append(json.loads(ln))
                except json.JSONDecodeError:
                    continue
        return out

    def _save(self, rows: List[Dict[str, Any]]) -> None:
        tmp = f"{self.path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            for r in rows:
                fh.write(json.dumps(r, separators=(",", ":"), sort_keys=True) + "\n")
        os.replace(tmp, self.path)

    def add(
        self,
        text: str,
        *,
        source: str = "cli",
        pinned: bool = False,
        ttl_seconds: int = 0,
        now_ts: int | None = None,
    ) -> Dict[str, Any]:
        now = int(time.time()) if now_ts is None else now_ts
        h = content_hash(text)
        rows = self._load()
        for r in rows:
            if r.get("id") == h:
                return {"ok": True, "dedup": True, "id": h}
        rec = {
            "id": h,
            "ts": now,
            "source": source,
            "text": text.strip(),
            "pinned": bool(pinned),
            "expires_at": (now + ttl_seconds) if ttl_seconds > 0 else 0,
            "entities": extract_entities(text),
        }
        rows.append(rec)
        self._save(rows)
        return {"ok": True, "dedup": False, "id": h}

    def recall(self, query: str, *, limit: int = 5, now_ts: int | None = None) -> List[Dict[str, Any]]:
        now = int(time.time()) if now_ts is None else now_ts
        q_terms = set(query.strip().lower().split())
        scored: List[tuple[int, Dict[str, Any]]] = []
        for r in self._load():
            exp = int(r.get("expires_at", 0))
            if exp > 0 and now >= exp:
                continue
            text_l = r.get("text", "").lower()
            score = sum(1 for t in q_terms if t in text_l)
            if r.get("pinned"):
                score += 10
            if score > 0 or not q_terms:
                scored.append((score, r))
        scored.sort(key=lambda x: (-x[0], -int(x[1].get("ts", 0))))
        return [r for _, r in scored[:max(1, limit)]]

    def forget(self, mem_id: str) -> bool:
        rows = self._load()
        new_rows = [r for r in rows if r.get("id") != mem_id]
        if len(new_rows) == len(rows):
            return False
        self._save(new_rows)
        return True

    def rollup(self, max_items: int = 5) -> str:
        rows = self.recall("", limit=max_items)
        parts = [f"- {r['text']}" for r in rows]
        return "\n".join(parts)


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        ms = MemoryStore(os.path.join(tmp, "mem.jsonl"))
        a1 = ms.add("Pinned rule for Zeux and Mneme", pinned=True, now_ts=100)
        a2 = ms.add("Pinned rule for Zeux and Mneme", pinned=True, now_ts=101)
        if not a2["dedup"] or a1["id"] != a2["id"]:
            return 0
        ms.add("OTP code 4821", ttl_seconds=10, now_ts=100)
        ms.add("Integral uses Titanium router", now_ts=100)

        hits = ms.recall("titanium", now_ts=105)
        if not hits or hits[0]["pinned"] is not True:
            return 0

        after_exp = ms.recall("otp", now_ts=120)
        if any("4821" in r["text"] for r in after_exp):
            return 0

        if not ms.forget(a1["id"]):
            return 0
        if ms.forget(a1["id"]):
            return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)
    print(json.dumps({"ok": True, "module": "integral_memory"}, sort_keys=True))
