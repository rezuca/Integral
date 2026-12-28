#!/usr/bin/env python3
"""integral_runtime.py — Chaining, priority queue, cooldowns, latency, and circuit breaker."""

from __future__ import annotations

import heapq
import json
import sys
import time
from typing import Any, Callable, Dict, List, Tuple


class PriorityQueue:
    """Min-heap priority queue (lower number = higher priority)."""

    def __init__(self) -> None:
        self._heap: List[Tuple[int, int, Dict[str, Any]]] = []
        self._seq = 0

    def push(self, item: Dict[str, Any], priority: int = 5) -> None:
        self._seq += 1
        heapq.heappush(self._heap, (int(priority), self._seq, item))

    def pop(self) -> Dict[str, Any] | None:
        if not self._heap:
            return None
        return heapq.heappop(self._heap)[2]

    def __len__(self) -> int:
        return len(self._heap)


class CircuitBreaker:
    """Trips an organ offline after consecutive failures until cooldown expires."""

    def __init__(self, failure_threshold: int = 3, cooldown_sec: int = 30) -> None:
        self.failure_threshold = max(1, failure_threshold)
        self.cooldown_sec = max(1, cooldown_sec)
        self._failures: Dict[str, int] = {}
        self._open_until: Dict[str, int] = {}

    def is_available(self, organ: str, now_ts: int | None = None) -> bool:
        now = int(time.time()) if now_ts is None else now_ts
        until = self._open_until.get(organ, 0)
        if until > now:
            return False
        if until != 0 and now >= until:
            self._open_until.pop(organ, None)
            self._failures[organ] = 0
        return True

    def record_success(self, organ: str) -> None:
        self._failures[organ] = 0
        self._open_until.pop(organ, None)

    def record_failure(self, organ: str, now_ts: int | None = None) -> bool:
        now = int(time.time()) if now_ts is None else now_ts
        count = self._failures.get(organ, 0) + 1
        self._failures[organ] = count
        if count >= self.failure_threshold:
            self._open_until[organ] = now + self.cooldown_sec
            return True
        return False


class CooldownTracker:
    """Per-organ minimum interval guard (integer seconds)."""

    def __init__(self, min_interval_sec: int = 2) -> None:
        self.min_interval_sec = max(0, min_interval_sec)
        self._last_run: Dict[str, int] = {}

    def allow(self, organ: str, now_ts: int | None = None) -> bool:
        now = int(time.time()) if now_ts is None else now_ts
        last = self._last_run.get(organ)
        if last is not None and (now - last) < self.min_interval_sec:
            return False
        self._last_run[organ] = now
        return True


def run_chain(
    steps: List[str],
    payload: Dict[str, Any],
    handlers: Dict[str, Callable[[Dict[str, Any]], Any]],
    *,
    fallbacks: Dict[str, str] | None = None,
) -> Dict[str, Any]:
    """Execute a multi-step organ chain passing output forward with ms latency."""
    results: List[Dict[str, Any]] = []
    cur = dict(payload)
    fb = fallbacks or {}

    for step in steps:
        fn = handlers.get(step)
        chosen = step
        if fn is None and step in fb and fb[step] in handlers:
            chosen = fb[step]
            fn = handlers[chosen]
        if fn is None:
            results.append({"step": step, "chosen": chosen, "ok": False, "ms": 0})
            continue
        t0 = time.monotonic_ns()
        out = fn(cur)
        ms = int((time.monotonic_ns() - t0) // 1_000_000)
        cur["last_output"] = out
        results.append({"step": step, "chosen": chosen, "ok": True, "ms": ms, "output": out})

    return {"steps": results, "final": cur.get("last_output")}


def selftest() -> int:
    pq = PriorityQueue()
    pq.push({"id": "low"}, priority=10)
    pq.push({"id": "urgent"}, priority=1)
    first = pq.pop()
    if not first or first["id"] != "urgent":
        return 0

    cb = CircuitBreaker(failure_threshold=2, cooldown_sec=10)
    if not cb.is_available("zeux", now_ts=100):
        return 0
    cb.record_failure("zeux", now_ts=100)
    if not cb.is_available("zeux", now_ts=100):
        return 0
    tripped = cb.record_failure("zeux", now_ts=101)
    if not tripped or cb.is_available("zeux", now_ts=105):
        return 0
    if not cb.is_available("zeux", now_ts=112):
        return 0

    cd = CooldownTracker(min_interval_sec=5)
    if not cd.allow("eikon", now_ts=10):
        return 0
    if cd.allow("eikon", now_ts=12):
        return 0
    if not cd.allow("eikon", now_ts=16):
        return 0

    chain = run_chain(
        ["mneme", "zeux", "missing"],
        {"text": "hi"},
        {"mneme": lambda p: "mem:ok", "zeux": lambda p: f"ans:{p.get('last_output')}"},
        fallbacks={"missing": "zeux"},
    )
    if len(chain["steps"]) != 3:
        return 0
    if chain["steps"][1]["output"] != "ans:mem:ok":
        return 0
    if chain["steps"][2]["chosen"] != "zeux":
        return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)
    print(json.dumps({"ok": True, "module": "integral_runtime"}, sort_keys=True))
