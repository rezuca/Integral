#!/usr/bin/env python3
"""integral_mcp.py — Zero-dependency stdio MCP (JSON-RPC 2.0) server for Integral Intelligence (∫).

Exposes Integral's control plane as standard MCP tools:
  integral_status, integral_run, integral_held, integral_approve, integral_deny, integral_trace
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any, Dict, List

import integral
import integral_confirm
import integral_loop
import integral_organs

TOOLS: List[Dict[str, Any]] = [
    {"name": "integral_status", "description": "Probe live organs, senses, and Titanium runtime."},
    {"name": "integral_run", "description": "Run a prompt through intake, Scar gate, and C11 router."},
    {"name": "integral_held", "description": "List held Kerykon actions awaiting confirmation."},
    {"name": "integral_approve", "description": "Approve and execute a held action by id."},
    {"name": "integral_deny", "description": "Deny and drop a held action by id."},
    {"name": "integral_trace", "description": "Read recent compact Mneme trace entries."},
]


def handle_rpc(
    req: Dict[str, Any],
    *,
    trace_path: str | None = None,
    queue_path: str | None = None,
) -> Dict[str, Any]:
    rpc_id = req.get("id")
    method = req.get("method", "")
    params = req.get("params") or {}

    if method == "initialize":
        result: Any = {
            "protocolVersion": "2024-11-05",
            "serverInfo": {"name": "integral"},
            "capabilities": {"tools": {}},
        }
    elif method == "tools/list":
        result = {"tools": TOOLS}
    elif method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        if name == "integral_status":
            data: Any = integral.status_report()
        elif name == "integral_run":
            data = integral.run_command(
                str(args.get("text", "")),
                max_active=int(args.get("max_active", 2)),
                trace_path=trace_path,
                queue_path=queue_path,
            )
        elif name == "integral_held":
            data = integral_confirm.list_held(queue_path=queue_path)
        elif name == "integral_approve":
            data = integral_confirm.approve(
                str(args.get("id", "")),
                integral_organs.build_handlers()["kerykon"],
                queue_path=queue_path,
            )
        elif name == "integral_deny":
            data = integral_confirm.deny(str(args.get("id", "")), queue_path=queue_path)
        elif name == "integral_trace":
            data = integral_loop.read_recent_traces(
                limit=int(args.get("limit", 10)),
                trace_path=trace_path,
            )
        else:
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {"code": -32601, "message": f"unknown tool: {name}"},
            }
        result = {"content": [{"type": "text", "text": json.dumps(data, sort_keys=True)}]}
    else:
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "error": {"code": -32601, "message": f"unknown method: {method}"},
        }

    return {"jsonrpc": "2.0", "id": rpc_id, "result": result}


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tpath = os.path.join(tmp, "trace.jsonl")
        qpath = os.path.join(tmp, "queue.json")

        init = handle_rpc({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
        if init.get("result", {}).get("serverInfo", {}).get("name") != "integral":
            return 0

        listed = handle_rpc({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        if len(listed.get("result", {}).get("tools", [])) != len(TOOLS):
            return 0

        called = handle_rpc(
            {
                "jsonrpc": "2.0",
                "id": 3,
                "method": "tools/call",
                "params": {"name": "integral_run", "arguments": {"text": "explain math"}},
            },
            trace_path=tpath,
            queue_path=qpath,
        )
        if "result" not in called:
            return 0

        bad = handle_rpc(
            {
                "jsonrpc": "2.0",
                "id": 4,
                "method": "tools/call",
                "params": {"name": "no_such_tool", "arguments": {}},
            }
        )
        if "error" not in bad:
            return 0

    return 1


def main() -> int:
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            resp = handle_rpc(req)
        sys.stdout.write(json.dumps(resp, separators=(",", ":")) + "\n")
        sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
