#!/usr/bin/env python3
"""integral_vault.py — Encrypted local secret vault for Integral (∫).

Stores API tokens, webhook keys, and organ credentials using `integral_shield`
PBKDF2-HMAC-SHA256 + Encrypt-then-MAC (`INT-SHIELD:`) envelopes in a single
Termux-safe JSON file. Only key names are listed unencrypted; values stay sealed.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from typing import Any, Dict, List

import integral_shield


def default_vault_path() -> str:
    base = os.environ.get("INTEGRAL_HOME") or os.environ.get("TMPDIR") or tempfile.gettempdir()
    return os.path.join(base, "integral_vault.json")


def _load(path: str | None = None) -> Dict[str, str]:
    target = path or default_vault_path()
    try:
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
            if isinstance(data, dict):
                return {str(k): str(v) for k, v in data.items()}
    except (OSError, json.JSONDecodeError):
        pass
    return {}


def _save(data: Dict[str, str], path: str | None = None) -> None:
    target = path or default_vault_path()
    parent = os.path.dirname(os.path.abspath(target))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{target}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, sort_keys=True, indent=2)
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, target)


def set_secret(
    name: str,
    value: str,
    passphrase: str,
    *,
    vault_path: str | None = None,
    iterations: int = integral_shield.PBKDF2_ITERS,
) -> Dict[str, Any]:
    key = name.strip()
    if not key:
        return {"ok": False, "error": "empty secret name"}
    if not passphrase:
        return {"ok": False, "error": "empty passphrase"}
    data = _load(vault_path)
    data[key] = integral_shield.seal_secret(value, passphrase, iterations=iterations)
    _save(data, vault_path)
    return {"ok": True, "name": key, "count": len(data)}


def get_secret(name: str, passphrase: str, *, vault_path: str | None = None) -> Dict[str, Any]:
    data = _load(vault_path)
    env = data.get(name.strip())
    if env is None:
        return {"ok": False, "error": "not found"}
    res = integral_shield.open_secret(env, passphrase)
    if not res.get("ok"):
        return {"ok": False, "error": res.get("error", "decrypt failed")}
    return {"ok": True, "name": name.strip(), "value": res["plaintext"]}


def delete_secret(name: str, *, vault_path: str | None = None) -> Dict[str, Any]:
    key = name.strip()
    data = _load(vault_path)
    if key not in data:
        return {"ok": False, "error": "not found"}
    del data[key]
    _save(data, vault_path)
    return {"ok": True, "deleted": key, "count": len(data)}


def list_secrets(*, vault_path: str | None = None) -> List[str]:
    return sorted(_load(vault_path).keys())


def rotate_passphrase(
    old_passphrase: str,
    new_passphrase: str,
    *,
    vault_path: str | None = None,
    iterations: int = integral_shield.PBKDF2_ITERS,
) -> Dict[str, Any]:
    if not new_passphrase:
        return {"ok": False, "error": "empty new passphrase"}
    data = _load(vault_path)
    plain: Dict[str, str] = {}
    for k, env in data.items():
        res = integral_shield.open_secret(env, old_passphrase)
        if not res.get("ok"):
            return {"ok": False, "error": f"failed to unlock key '{k}'"}
        plain[k] = res["plaintext"]
    re_sealed = {k: integral_shield.seal_secret(v, new_passphrase, iterations=iterations) for k, v in plain.items()}
    _save(re_sealed, vault_path)
    return {"ok": True, "rotated": len(re_sealed)}


def selftest() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        vp = os.path.join(tmp, "vault.json")
        if not set_secret("NEMA_SECRET", "s3cr3t-val", "pass-1", vault_path=vp, iterations=15_000)["ok"]:
            return 0
        if list_secrets(vault_path=vp) != ["NEMA_SECRET"]:
            return 0
        got = get_secret("NEMA_SECRET", "pass-1", vault_path=vp)
        if not got["ok"] or got["value"] != "s3cr3t-val":
            return 0
        if get_secret("NEMA_SECRET", "wrong", vault_path=vp)["ok"]:
            return 0
        if not rotate_passphrase("pass-1", "pass-2", vault_path=vp, iterations=15_000)["ok"]:
            return 0
        if get_secret("NEMA_SECRET", "pass-1", vault_path=vp)["ok"]:
            return 0
        if get_secret("NEMA_SECRET", "pass-2", vault_path=vp)["value"] != "s3cr3t-val":
            return 0
        if not delete_secret("NEMA_SECRET", vault_path=vp)["ok"]:
            return 0
        if list_secrets(vault_path=vp) != []:
            return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    if len(argv) >= 2 and argv[1] == "list":
        print(json.dumps({"keys": list_secrets()}, sort_keys=True))
        return 0
    pw = os.environ.get("INTEGRAL_VAULT_PASS", "")
    if len(argv) >= 4 and argv[1] == "set":
        print(json.dumps(set_secret(argv[2], argv[3], pw), sort_keys=True))
        return 0
    if len(argv) >= 3 and argv[1] == "get":
        res = get_secret(argv[2], pw)
        print(json.dumps(res, sort_keys=True))
        return 0 if res.get("ok") else 1
    if len(argv) >= 3 and argv[1] == "delete":
        res = delete_secret(argv[2])
        print(json.dumps(res, sort_keys=True))
        return 0 if res.get("ok") else 1
    print(json.dumps({"ok": False, "usage": "integral_vault.py [list|set <k> <v>|get <k>|delete <k>|--selftest]"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
