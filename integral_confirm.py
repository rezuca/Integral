#!/usr/bin/env python3
"""integral_confirm.py — Explicit confirm/deny gate for held Kerykon actions (weight 500).

Persists pending actions in a local JSON queue (respecting TMPDIR / cwd, no /tmp hardcode).
"""

from __future__ import annotations

import json
import os
import tempfile
import time
import uuid
from typing import Any, Callable, Dict, List


def default_queue_path() -> str:
    env_path = os.environ.get("INTEGRAL_QUEUE_PATH", "").strip()
    if env_path:
        return env_path
    base = os.environ.get("TMPDIR") or tempfile.gettempdir() or "."
    return os.path.join(base, "integral_confirm_queue.json")


def _load(path: str) -> Dict[str, Any]:
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
            return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


def _save(path: str, data: Dict[str, Any]) -> None:
    tmp_path = f"{path}.tmp"
    with open(tmp_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, separators=(",", ":"), sort_keys=True)
    os.replace(tmp_path, path)


def enqueue(
    organ: str,
    payload: Dict[str, Any],
    queue_path: str | None = None,
) -> str:
    """Stage a held action and return its opaque confirmation id."""
    path = queue_path or default_queue_path()
    q = _load(path)
    action_id = uuid.uuid4().hex[:8]
    q[action_id] = {
        "id": action_id,
        "organ": organ,
        "payload": payload,
        "ts": int(time.time()),
        "status": "held",
    }
    _save(path, q)
    return action_id


def list_held(queue_path: str | None = None) -> List[Dict[str, Any]]:
    path = queue_path or default_queue_path()
    return [v for v in _load(path).values() if v.get("status") == "held"]


def approve(
    action_id: str,
    executor: Callable[[Dict[str, Any]], Any],
    queue_path: str | None = None,
) -> Dict[str, Any]:
    """Explicitly approve and run a held action once."""
    path = queue_path or default_queue_path()
    q = _load(path)
    item = q.get(action_id)
    if not item or item.get("status") != "held":
        return {"ok": False, "reason": "not found or already resolved"}
    result = executor(item["payload"])
    item["status"] = "approved"
    q[action_id] = item
    _save(path, q)
    return {"ok": True, "id": action_id, "organ": item["organ"], "result": result}


def deny(action_id: str, queue_path: str | None = None) -> Dict[str, Any]:
    """Drop a held action without executing it."""
    path = queue_path or default_queue_path()
    q = _load(path)
    item = q.get(action_id)
    if not item or item.get("status") != "held":
        return {"ok": False, "reason": "not found or already resolved"}
    item["status"] = "denied"
    q[action_id] = item
    _save(path, q)
    return {"ok": True, "id": action_id, "status": "denied"}


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "queue.json")
        aid1 = enqueue("kerykon", {"text": "send email"}, queue_path=path)
        aid2 = enqueue("kerykon", {"text": "delete temp"}, queue_path=path)
        if len(list_held(queue_path=path)) != 2:
            return 0

        ran: List[str] = []
        r_ok = approve(aid1, lambda p: ran.append(p["text"]) or "sent", queue_path=path)
        if not r_ok["ok"] or ran != ["send email"]:
            return 0

        r_deny = deny(aid2, queue_path=path)
        if not r_deny["ok"] or r_deny["status"] != "denied":
            return 0

        if len(list_held(queue_path=path)) != 0:
            return 0

    return 1


if __name__ == "__main__":
    import sys

    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(list_held(), sort_keys=True))
