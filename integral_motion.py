#!/usr/bin/env python3
"""integral_motion.py — Pure-integer 2D occupancy grid, A* path planner, and frame trajectory.

Zero external dependencies, zero floating-point arithmetic.
"""

from __future__ import annotations

import heapq
import json
import sys
from typing import Dict, List, Set, Tuple

import integral_robotics

Coord = Tuple[int, int]


class OccupancyGrid:
    """Compact 2D integer grid map (0=free, 1=obstacle)."""

    def __init__(self, width: int, height: int) -> None:
        self.width = max(1, int(width))
        self.height = max(1, int(height))
        self._blocked: Set[Coord] = set()

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    def set_obstacle(self, x: int, y: int) -> None:
        if self.in_bounds(x, y):
            self._blocked.add((int(x), int(y)))

    def is_free(self, x: int, y: int) -> bool:
        return self.in_bounds(x, y) and (x, y) not in self._blocked


def astar_plan(grid: OccupancyGrid, start: Coord, goal: Coord) -> List[Coord]:
    """Integer Manhattan A* shortest path on a 4-connected occupancy grid."""
    if not grid.is_free(*start) or not grid.is_free(*goal):
        return []

    def h(a: Coord, b: Coord) -> int:
        return abs(a[0] - b[0]) + abs(a[1] - b[1])

    heap: List[Tuple[int, int, Coord]] = [(h(start, goal), 0, start)]
    came_from: Dict[Coord, Coord] = {}
    g_score: Dict[Coord, int] = {start: 0}

    while heap:
        _, g, cur = heapq.heappop(heap)
        if cur == goal:
            path: List[Coord] = [cur]
            while cur in came_from:
                cur = came_from[cur]
                path.append(cur)
            path.reverse()
            return path

        if g > g_score.get(cur, 10**9):
            continue

        cx, cy = cur
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if not grid.is_free(nx, ny):
                continue
            nxt = (nx, ny)
            ng = g + 1
            if ng < g_score.get(nxt, 10**9):
                g_score[nxt] = ng
                came_from[nxt] = cur
                heapq.heappush(heap, (ng + h(nxt, goal), ng, nxt))

    return []


def plan_to_frames(path: List[Coord], *, cell_mm: int = 100) -> List[str]:
    """Convert a grid path into checksummed UART command frames ($INT,CMD,VAL,SEQ*XX)."""
    frames: List[str] = []
    seq = 1
    for i in range(1, len(path)):
        x0, y0 = path[i - 1]
        x1, y1 = path[i]
        dx = (x1 - x0) * cell_mm
        dy = (y1 - y0) * cell_mm
        if dx > 0:
            frames.append(integral_robotics.encode_frame("MOVE_E", dx, seq))
        elif dx < 0:
            frames.append(integral_robotics.encode_frame("MOVE_W", -dx, seq))
        elif dy > 0:
            frames.append(integral_robotics.encode_frame("MOVE_N", dy, seq))
        elif dy < 0:
            frames.append(integral_robotics.encode_frame("MOVE_S", -dy, seq))
        seq += 1
    return frames


def workspace_reachable(x_mm: int, y_mm: int, link1_mm: int, link2_mm: int) -> bool:
    """Pure-integer 2-link planar arm reachability check (zero sqrt, zero float)."""
    r2 = int(x_mm) * int(x_mm) + int(y_mm) * int(y_mm)
    outer = int(link1_mm) + int(link2_mm)
    inner = abs(int(link1_mm) - int(link2_mm))
    return (inner * inner) <= r2 <= (outer * outer)


def selftest() -> int:
    grid = OccupancyGrid(6, 6)
    # Vertical wall with a gap at (2, 4)
    for y in range(4):
        grid.set_obstacle(2, y)

    path = astar_plan(grid, (0, 0), (4, 0))
    if not path or path[0] != (0, 0) or path[-1] != (4, 0):
        return 0
    if any(not grid.is_free(x, y) for x, y in path):
        return 0

    frames = plan_to_frames(path, cell_mm=100)
    if len(frames) != len(path) - 1:
        return 0
    for f in frames:
        if not integral_robotics.decode_frame(f)["ok"]:
            return 0

    # Completely blocked goal returns empty path.
    grid2 = OccupancyGrid(3, 3)
    grid2.set_obstacle(1, 0)
    grid2.set_obstacle(0, 1)
    if astar_plan(grid2, (0, 0), (2, 2)) != []:
        return 0

    # Integer 2-link reachability (arm links 300mm + 200mm -> ring [100, 500])
    if not workspace_reachable(400, 0, 300, 200):
        return 0
    if workspace_reachable(600, 0, 300, 200):
        return 0
    if workspace_reachable(50, 0, 300, 200):
        return 0

    return 1


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        raise SystemExit(0 if ok == 1 else 1)

    print(json.dumps({"ok": True, "module": "integral_motion"}, sort_keys=True))
