#!/usr/bin/env python3
"""integral_propose.py — Safe LLM proposal hook for Integral (∫) Grow + RSI.

Accepts candidate micro-skills drafted by Zeux, Kerykon, or any OpenAI-compatible
local endpoint (or raw text/file piped from a model) and forces every draft through:
  1. Fence extraction & basic sanity checks
  2. `integral_grow.vet_source()` AST safety gate (zero unsafe imports/builtins/tokens)
  3. Isolated `python3 -I` sandbox `selftest()` + optional benchmark verification
  4. Promote-only-if-better gate + optional `integral_rsi` optimization pass

Untrusted model outputs never run directly in the main process and can never touch
immutable safety gates (`scar_decision`, `estop`, `stop_mm`, `shield_enabled`).
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

import integral_grow
import integral_rsi

FENCE_RE = re.compile(r"```(?:python|py)?\s*\n(.*?)```", re.DOTALL | re.IGNORECASE)


def build_prompt(
    name: str,
    goal: str,
    benchmark_cases: Optional[List[Dict[str, Any]]] = None,
) -> str:
    """Build a strict, compact prompt for Zeux / Kerykon to draft a safe micro-skill."""
    allowed = ", ".join(sorted(integral_grow.ALLOWED_IMPORTS))
    lines = [
        f"Write a single self-contained Python micro-skill named '{name}'.",
        f"Goal: {goal}",
        "Required contract:",
        "- Define `def run(payload):` returning a JSON-serializable dict with `'ok': True` (or `False` on bad input).",
        "- Define `def selftest():` returning `True` only when assertions pass.",
        f"- Allowed imports ONLY: {allowed}.",
        "- Forbidden: eval, exec, open, compile, __import__, subprocess, socket, urllib, http, os, sys.",
        "- Never reference: scar_decision, estop, stop_mm, shield_enabled.",
        "- Prefer pure integer math when possible.",
    ]
    if benchmark_cases:
        lines.append("Benchmark examples:")
        lines.append(json.dumps(benchmark_cases[:3], sort_keys=True))
    lines.append("Output ONLY one ```python code block.")
    return "\n".join(lines)


def extract_code(text: str) -> str:
    """Extract Python source from a markdown code fence, or return stripped raw text."""
    if not isinstance(text, str):
        return ""
    m = FENCE_RE.search(text)
    if m:
        return m.group(1).strip() + "\n"
    return text.strip() + ("\n" if text.strip() else "")


def call_openai_compat(
    endpoint: str,
    prompt: str,
    model: str = "",
    api_key: str = "",
    timeout_s: int = 30,
) -> Dict[str, Any]:
    """Send a chat-completion request to a local/remote OpenAI-compatible server (e.g., Zeux)."""
    url = endpoint.rstrip("/")
    if not url.endswith("/chat/completions"):
        if not url.endswith("/v1"):
            url = f"{url}/v1/chat/completions"
        else:
            url = f"{url}/chat/completions"

    body: Dict[str, Any] = {
        "messages": [
            {"role": "system", "content": "You output concise, safe, pure-stdlib Python code blocks only."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0,
    }
    if model:
        body["model"] = model

    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=max(1, int(timeout_s))) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return {"ok": False, "error": f"endpoint_unreachable:{exc}"}

    try:
        data = json.loads(raw)
        content = data["choices"][0]["message"]["content"]
    except (json.JSONDecodeError, KeyError, IndexError, TypeError):
        return {"ok": False, "error": "invalid_endpoint_response"}

    return {"ok": True, "text": str(content)}


def propose_skill(
    name: str,
    goal: str,
    candidate_text: Optional[str] = None,
    endpoint: Optional[str] = None,
    model: str = "",
    api_key: str = "",
    benchmark_cases: Optional[List[Dict[str, Any]]] = None,
    rsi_gens: int = 0,
    require_redteam: bool = True,
    grow: Optional[integral_grow.GrowEngine] = None,
    rsi: Optional[integral_rsi.RSIEngine] = None,
) -> Dict[str, Any]:
    """Draft (or accept), vet, sandbox-test, promote, and optionally RSI-optimize a skill."""
    eng = grow or integral_grow.GrowEngine()
    prompt = build_prompt(name, goal, benchmark_cases=benchmark_cases)

    if candidate_text is None:
        if not endpoint:
            return {"ok": False, "error": "missing_candidate_or_endpoint", "prompt": prompt}
        reply = call_openai_compat(endpoint, prompt, model=model, api_key=api_key)
        if not reply.get("ok"):
            return reply
        candidate_text = reply["text"]

    code = extract_code(candidate_text)
    if not code.strip():
        return {"ok": False, "stage": "extract", "error": "empty_code"}

    if require_redteam:
        import integral_adversary
        rt = integral_adversary.redteam_source(code)
        if not rt.get("ok"):
            return {"ok": False, "stage": "redteam", "detail": rt}

    origin = f"llm:{model or 'external'}" if endpoint else "proposal:text"
    promo = eng.propose_and_promote(name, code, benchmark_cases=benchmark_cases, origin=origin)
    if not promo.get("ok"):
        return {"ok": False, "stage": promo.get("stage", "promote"), "detail": promo}

    result: Dict[str, Any] = {"ok": True, "name": name, "promotion": promo}
    if rsi_gens > 0 and benchmark_cases:
        rsi_eng = rsi or integral_rsi.RSIEngine(grow=eng)
        result["rsi"] = rsi_eng.run_cycle(name, bench_cases=benchmark_cases, generations=rsi_gens)
    return result


def selftest() -> int:
    # 1. Fence extraction
    sample_reply = (
        "Here is your skill:\n"
        "```python\n"
        '"""Clamp integer to [lo, hi]."""\n\n'
        "def run(payload):\n"
        "    if not isinstance(payload, dict):\n"
        "        return {'ok': False, 'error': 'bad_payload'}\n"
        "    v = 0 if payload.get('v') is None else payload.get('v')\n"
        "    lo = 0 if payload.get('lo') is None else payload.get('lo')\n"
        "    hi = 100 if payload.get('hi') is None else payload.get('hi')\n"
        "    if any(isinstance(x, bool) or not isinstance(x, int) for x in (v, lo, hi)):\n"
        "        return {'ok': False, 'error': 'invalid_type'}\n"
        "    if lo > hi:\n"
        "        return {'ok': False, 'error': 'bad_bounds'}\n"
        "    return {'ok': True, 'value': max(lo, min(hi, v))}\n\n"
        "def selftest():\n"
        "    return run({'v': 150, 'lo': 0, 'hi': 100})['value'] == 100\n"
        "```\n"
        "Done."
    )
    cases = [
        {"input": {"v": 150, "lo": 0, "hi": 100}, "expect": {"ok": True, "value": 100}},
        {"input": {"v": -5, "lo": 0, "hi": 100}, "expect": {"ok": True, "value": 0}},
        {"input": {"v": 5, "lo": 10, "hi": 2}, "expect": {"ok": False, "error": "bad_bounds"}},
    ]

    with tempfile.TemporaryDirectory(prefix="integral_prop_test_") as td:
        grow = integral_grow.GrowEngine(root=os.path.join(td, "skills"))
        rsi = integral_rsi.RSIEngine(grow=grow, root=os.path.join(td, "rsi"))

        # 2. Valid LLM-drafted proposal passes gate, promotes, and runs RSI polish
        ok_res = propose_skill(
            "int_clamp",
            "Clamp integer into [lo, hi]",
            candidate_text=sample_reply,
            benchmark_cases=cases,
            rsi_gens=2,
            grow=grow,
            rsi=rsi,
        )
        if not ok_res.get("ok") or not ok_res["promotion"].get("promoted"):
            return 0
        if not ok_res.get("rsi", {}).get("ok"):
            return 0

        # 3. Hallucinated/unsafe LLM output is cleanly blocked before promotion
        unsafe_reply = (
            "```python\n"
            "import os\n"
            "def run(p):\n"
            "    return {'ok': True, 'x': eval('1+1')}\n"
            "def selftest():\n"
            "    return True\n"
            "```\n"
        )
        bad_res = propose_skill("bad_llm", "Unsafe skill", candidate_text=unsafe_reply, grow=grow)
        if bad_res.get("ok") or bad_res.get("stage") != "ast_vet":
            return 0

        # 4. Buggy (syntactically valid but failing selftest) LLM output is blocked by sandbox
        buggy_reply = (
            "```python\n"
            "def run(p):\n"
            "    return {'ok': True, 'v': 1}\n"
            "def selftest():\n"
            "    return run({})['v'] == 999\n"
            "```\n"
        )
        bug_res = propose_skill("buggy_llm", "Buggy skill", candidate_text=buggy_reply, grow=grow)
        if bug_res.get("ok") or bug_res.get("stage") != "sandbox":
            return 0

        # 5. Fragile LLM output (weak selftest passes, crashes on null/wrong_types) is blocked by redteam
        fragile_reply = (
            "```python\n"
            "def run(p):\n"
            "    return {'ok': True, 'v': int(p['steps'])}\n"
            "def selftest():\n"
            "    return run({'steps': 2})['v'] == 2\n"
            "```\n"
        )
        frag_res = propose_skill("fragile_llm", "Fragile skill", candidate_text=fragile_reply, grow=grow)
        if frag_res.get("ok") or frag_res.get("stage") != "redteam":
            return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": True, "usage": "integral.py propose <name> <goal> [--file f|--endpoint url] [--model m] [--rsi N]"}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
