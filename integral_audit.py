#!/usr/bin/env python3
"""integral_audit.py — Automated invariant & release-gate auditor for Integral (∫).

Proves four hard repo invariants across all files:
  1. Zero third-party Python imports (stdlib + local `integral_*` only)
  2. Zero hardcoded `/tmp/` paths inside Python code literals
  3. Zero versioned branding (`Integral vX.Y`) in top-level docs/headers
  4. Valid, up-to-date `MANIFEST.sha256`
"""

from __future__ import annotations

import ast
import json
import os
import re
import sys
from typing import Any, Dict, List

import integral_verify

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
VERSION_RE = re.compile(r"\bintegral\s+v\d+\.\d+", re.I)


def audit_repo(root: str = BASE_DIR) -> Dict[str, Any]:
    issues: List[str] = []
    stdlib = set(sys.stdlib_module_names)
    py_checked = 0
    doc_checked = 0

    for fn in sorted(os.listdir(root)):
        full = os.path.join(root, fn)
        if not os.path.isfile(full):
            continue

        if fn.endswith(".py"):
            py_checked += 1
            with open(full, "r", encoding="utf-8") as f:
                src = f.read()
            tree = ast.parse(src, filename=fn)
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        if top not in stdlib and not top.startswith("integral"):
                            issues.append(f"{fn}: non-stdlib import '{top}'")
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    if top not in stdlib and not top.startswith("integral"):
                        issues.append(f"{fn}: non-stdlib from-import '{top}'")
                elif isinstance(node, ast.Constant) and isinstance(node.value, str):
                    if fn != "integral_audit.py" and node.value.startswith("/tmp/"):
                        issues.append(f"{fn}: hardcoded '/tmp/' literal")

        elif fn.endswith(".md"):
            doc_checked += 1
            with open(full, "r", encoding="utf-8") as f:
                txt = f.read()
            if VERSION_RE.search(txt):
                issues.append(f"{fn}: found versioned Integral branding")

    manifest_ok = bool(integral_verify.verify_manifest(root).get("ok"))
    if not manifest_ok:
        issues.append("MANIFEST.sha256: verification failed")

    return {
        "ok": len(issues) == 0,
        "py_checked": py_checked,
        "doc_checked": doc_checked,
        "manifest_ok": manifest_ok,
        "issues": issues,
    }


def selftest() -> int:
    res = audit_repo()
    if not res["ok"]:
        print(json.dumps(res, indent=2), file=sys.stderr)
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps(audit_repo(), sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
