#!/usr/bin/env python3
"""integral_slam.py — Pure-integer 2D occupancy log-odds mapper (TinySLAM core).

Uses zero floats and zero external dependencies:
  - Bresenham integer raycasting from robot pose `(rx, ry)` to hit `(hx, hy)`
  - Clamped integer log-odds cells in `[-127, +127]` (`l_free=-15`, `l_occ=+40`)
  - `to_ascii()` compact renderer for terminal / mobile inspection
"""

from __future__ import annotations

import json
import sys
from typing import Dict, List, Tuple

L_MIN = -127
L_MAX = 127
L_FREE = -15
L_OCC = 40
OCC_THRESH = 25
FREE_THRESH = -15


def bresenham_line(x0: int, y0: int, x1: int, y1: int) -> List[Tuple[int, int]]:
    """Pure-integer Bresenham line algorithm from (x0, y0) to (x1, y1)."""
    pts: List[Tuple[int, int]] = []
    dx = abs(x1 - x0)
    dy = abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx - dy
    x, y = int(x0), int(y0)
    while True:
        pts.append((x, y))
        if x == x1 and y == y1:
            break
        e2 = err * 2
        if e2 > -dy:
            err -= dy
            x += sx
        if e2 < dx:
            err += dx
            y += sy
    return pts


class LogOddsMap:
    """Bounded 2D integer occupancy grid using clamped log-odds updates."""

    def __init__(self, width: int = 12, height: int = 12) -> None:
        self.width = max(1, int(width))
        self.height = max(1, int(height))
        self.cells: List[List[int]] = [[0 for _ in range(self.width)] for _ in range(self.height)]

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def _add(self, x: int, y: int, delta: int) -> None:
        if self.in_bounds(x, y):
            v = self.cells[y][x] + int(delta)
            self.cells[y][x] = max(L_MIN, min(L_MAX, v))

    def integrate_ray(self, rx: int, ry: int, hx: int, hy: int, *, hit: bool = True) -> None:
        ray = bresenham_line(rx, ry, hx, hy)
        if not ray:
            return
        for px, py in ray[:-1]:
            self._add(px, py, L_FREE)
        ex, ey = ray[-1]
        self._add(ex, ey, L_OCC if hit else L_FREE)

    def cell_state(self, x: int, y: int) -> str:
        if not self.in_bounds(x, y):
            return "unknown"
        v = self.cells[y][x]
        if v >= OCC_THRESH:
            return "occupied"
        if v <= FREE_THRESH:
            return "free"
        return "unknown"

    def stats(self) -> Dict[str, int]:
        occ = free = unk = 0
        for row in self.cells:
            for v in row:
                if v >= OCC_THRESH:
                    occ += 1
                elif v <= FREE_THRESH:
                    free += 1
                else:
                    unk += 1
        return {"occupied": occ, "free": free, "unknown": unk}

    def to_ascii(self) -> str:
        lines: List[str] = []
        for row in self.cells:
            line = "".join("#" if v >= OCC_THRESH else ("." if v <= FREE_THRESH else "?") for v in row)
            lines.append(line)
        return "\n".join(lines)


def selftest() -> int:
    pts = bresenham_line(0, 0, 4, 2)
    if pts[0] != (0, 0) or pts[-1] != (4, 2) or len(pts) < 4:
        return 0

    m = LogOddsMap(8, 8)
    m.integrate_ray(1, 3, 6, 3, hit=True)
    if m.cell_state(6, 3) != "occupied":
        return 0
    if m.cell_state(3, 3) != "free":
        return 0
    if m.cell_state(0, 0) != "unknown":
        return 0
    st = m.stats()
    if st["occupied"] != 1 or st["free"] < 4:
        return 0
    txt = m.to_ascii()
    if "#" not in txt or "." not in txt or "?" not in txt:
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    m = LogOddsMap(10, 6)
    m.integrate_ray(1, 3, 8, 3, hit=True)
    m.integrate_ray(1, 3, 5, 0, hit=True)
    print(m.to_ascii())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
