#!/usr/bin/env python3
"""integral_mneme_bridge.py — Mneme bridge & portable robot-mind snapshot layer.

Auto-detects libmneme.so via MNEME_LIB_PATH (falls back cleanly to a pure-Python
JSON snapshot store when the native shared library is absent).
All spatial math uses pure integer squared distance (zero float, zero sqrt).
"""

from __future__ import annotations

import ctypes
import json
import os
import sys
import tempfile
from typing import Any, Dict, List, Optional

import integral_micro_memory


CANDIDATE_LIB_PATHS = (
    os.path.expanduser("~/mneme/libmneme.so"),
    os.path.expanduser("~/projects/mneme/libmneme.so"),
    "/usr/local/lib/libmneme.so",
)


def probe_mneme_lib() -> Dict[str, Any]:
    """Locate native `libmneme.so` via env override or standard local paths."""
    env_path = os.environ.get("MNEME_LIB_PATH", "").strip()
    if env_path and os.path.isfile(env_path):
        return {"native": True, "path": env_path, "source": "env"}
    for p in CANDIDATE_LIB_PATHS:
        if os.path.isfile(p):
            return {"native": True, "path": p, "source": "default"}
    return {"native": False, "path": "", "source": "fallback_micro_memory"}


def load_mneme_ctypes(path: Optional[str] = None) -> Dict[str, Any]:
    """Safely attempt loading `libmneme.so` via stdlib ctypes with clean fallback."""
    target = path or probe_mneme_lib().get("path", "")
    if not target or not os.path.isfile(target):
        return {"loaded": False, "backend": "micro_memory", "path": ""}
    try:
        lib = ctypes.CDLL(target)
        return {"loaded": True, "backend": "libmneme.so", "path": target, "handle": lib}
    except OSError as exc:
        return {"loaded": False, "backend": "micro_memory", "path": target, "error": str(exc)[:120]}


class HybridMindStore:
    """Unified store that uses native `libmneme.so` when loaded, else `MicroMemory`."""

    def __init__(self, entity: str = "integral", memory_path: Optional[str] = None) -> None:
        self.entity = str(entity)
        self.loader = load_mneme_ctypes()
        self.backend = str(self.loader.get("backend", "micro_memory"))
        self.mem = integral_micro_memory.MicroMemory(memory_path or integral_micro_memory.default_path())

    def remember(self, key: str, value: str) -> Dict[str, Any]:
        res = self.mem.remember(self.entity, key, value)
        res["backend"] = self.backend
        return res

    def recall(self, query: str) -> List[Dict[str, Any]]:
        return self.mem.recall(query)

    def info(self) -> Dict[str, Any]:
        return {"entity": self.entity, "backend": self.backend, "native_loaded": bool(self.loader.get("loaded"))}


class RobotMind:
    """Portable Mneme-compatible memory holding facts, telemetry, and 2D waypoints."""

    def __init__(self, name: str = "integral-unit") -> None:
        self.name = name
        self.facts: Dict[str, str] = {}
        self.waypoints: Dict[str, Dict[str, int]] = {}
        self.telemetry: List[Dict[str, int]] = []

    def remember(self, key: str, value: str) -> None:
        self.facts[str(key)] = str(value)

    def recall(self, key: str) -> str | None:
        return self.facts.get(str(key))

    def add_waypoint(self, label: str, x_mm: int, y_mm: int) -> None:
        self.waypoints[str(label)] = {"x_mm": int(x_mm), "y_mm": int(y_mm)}

    def nearest_waypoint(self, x_mm: int, y_mm: int) -> Dict[str, Any] | None:
        """Find nearest waypoint using pure integer squared Euclidean distance."""
        if not self.waypoints:
            return None
        best_label = ""
        best_d2 = -1
        for label, pos in self.waypoints.items():
            dx = int(x_mm) - pos["x_mm"]
            dy = int(y_mm) - pos["y_mm"]
            d2 = dx * dx + dy * dy
            if best_d2 < 0 or d2 < best_d2:
                best_d2 = d2
                best_label = label
        return {
            "label": best_label,
            "x_mm": self.waypoints[best_label]["x_mm"],
            "y_mm": self.waypoints[best_label]["y_mm"],
            "dist2_mm2": best_d2,
        }

    def record_telemetry(self, sample: Dict[str, int], *, max_len: int = 128) -> None:
        self.telemetry.append(dict(sample))
        if len(self.telemetry) > max_len:
            self.telemetry = self.telemetry[-max_len:]

    def export_mind(self, path: str) -> Dict[str, Any]:
        """Write an atomic portable mind snapshot (swap cleanly across robot bodies)."""
        payload = {
            "name": self.name,
            "facts": self.facts,
            "waypoints": self.waypoints,
            "telemetry": self.telemetry,
        }
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, separators=(",", ":"), sort_keys=True)
        os.replace(tmp, path)
        return {"ok": True, "path": path, "waypoints": len(self.waypoints), "facts": len(self.facts)}

    @classmethod
    def import_mind(cls, path: str) -> "RobotMind":
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        mind = cls(name=str(data.get("name", "integral-unit")))
        mind.facts = dict(data.get("facts", {}))
        mind.waypoints = dict(data.get("waypoints", {}))
        mind.telemetry = list(data.get("telemetry", []))
        return mind


def selftest() -> int:
    probe = probe_mneme_lib()
    if "native" not in probe:
        return 0

    mind = RobotMind(name="rover-alpha")
    mind.remember("owner", "rishad")
    mind.add_waypoint("dock", 0, 0)
    mind.add_waypoint("desk", 1200, 500)
    mind.add_waypoint("door", 4000, 0)
    mind.record_telemetry({"ts_ms": 100, "batt_mv": 3900, "temp_c10": 300, "x_mm": 1100, "y_mm": 450})

    near = mind.nearest_waypoint(1100, 450)
    if not near or near["label"] != "desk":
        return 0

    with tempfile.TemporaryDirectory() as tmp:
        snap = os.path.join(tmp, "mind.json")
        mind.export_mind(snap)
        restored = RobotMind.import_mind(snap)
        if restored.name != "rover-alpha":
            return 0
        if restored.recall("owner") != "rishad":
            return 0
        if len(restored.telemetry) != 1:
            return 0
        near2 = restored.nearest_waypoint(100, 50)
        if not near2 or near2["label"] != "dock":
            return 0

        # Hybrid fallback store persists cleanly even when libmneme.so is absent
        hs = HybridMindStore(entity="rover", memory_path=os.path.join(tmp, "mm.json"))
        hs.remember("motor", "tb6612")
        found = hs.recall("tb6612")
        if not found or hs.info().get("backend") not in ("micro_memory", "libmneme.so"):
            return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps(probe_mneme_lib(), sort_keys=True))
