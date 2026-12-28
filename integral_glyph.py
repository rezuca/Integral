#!/usr/bin/env python3
"""integral_glyph.py — Boxed 34-column Unicode TUI & mobile HUD for Integral (∫).

Exact 34-column boxed layout with Unicode box-drawing borders (┌─│├─└), solid
█/░ bars, and ▁▂▃▄▅▆▇█ pulse sparkline — tight enough to render cleanly inside
phone & floating Android windows with zero clipping or misaligned borders.
Supports:
  - 24-bit ANSI truecolor (--no-color fallback)
  - --ascii fallback (+-| and #/- bars)
  - --tui interactive prompt loop (run / a <id> / d <id> / m <mode> / q)
"""

from __future__ import annotations

import re
import sys
from typing import Any, Dict, List

ANSI_RE = re.compile(r"\033\[[0-9;]*m")
SPARK_UNI = "▁▂▃▄▅▆▇█"
SPARK_ASC = ".,:-=+*#"
INNER_W = 30  # Total line width = 2 ("│ ") + 30 + 2 (" │") = 34 columns

C_RESET   = "\033[0m"
C_BONE    = "\033[38;2;244;244;245m"
C_MUTED   = "\033[38;2;139;139;148m"
C_CRIMSON = "\033[38;2;230;34;67m"
C_AMBER   = "\033[38;2;245;158;11m"
C_GREEN   = "\033[38;2;34;197;94m"


def _strip_ansi(s: str) -> str:
    return ANSI_RE.sub("", s)


def _vlen(s: str) -> int:
    return len(_strip_ansi(s))


def _paint(text: str, code: str, color: bool) -> str:
    return f"{code}{text}{C_RESET}" if color else text


def _box_row(content: str, *, color: bool = False, ascii_mode: bool = False) -> str:
    v = _vlen(content)
    if v > INNER_W:
        # Trim plain text safely if ever exceeded (preserve no broken ANSI).
        plain = _strip_ansi(content)[:INNER_W]
        content = plain
        v = INNER_W
    pad = " " * (INNER_W - v)
    pipe = _paint("|" if ascii_mode else "│", C_MUTED, color)
    return f"{pipe} {content}{pad} {pipe}"


def bar(weight: int, max_weight: int = 1000, width: int = 8, *, ascii_mode: bool = False) -> str:
    cap = max(1, int(max_weight))
    w = max(0, min(cap, int(weight)))
    filled = (w * width) // cap
    on_ch = "#" if ascii_mode else "█"
    off_ch = "-" if ascii_mode else "░"
    return on_ch * filled + off_ch * (width - filled)


def sparkline(values: List[int], max_val: int = 5000, width: int = 8, *, ascii_mode: bool = False) -> str:
    chars = SPARK_ASC if ascii_mode else SPARK_UNI
    if not values:
        return chars[0] * min(6, width)
    tail = values[-width:]
    cap = max(1, int(max_val), max(tail))
    return "".join(chars[(max(0, int(v)) * (len(chars) - 1)) // cap] for v in tail)


def render_hud(
    weights: Dict[str, int],
    *,
    title: str = "INTEGRAL",
    scar_decision: str = "allow",
    mode: str = "balanced",
    max_weight: int = 1000,
    history: List[int] | None = None,
    echoes: Dict[str, int] | None = None,
    spike: bool = False,
    held_items: List[Dict[str, Any]] | None = None,
    color: bool = False,
    ascii_mode: bool = False,
) -> str:
    """Render an exact 34-column boxed Unicode HUD (zero clipping on mobile)."""
    tl = "+" if ascii_mode else "┌"
    tr = "+" if ascii_mode else "┐"
    bl = "+" if ascii_mode else "└"
    br = "+" if ascii_mode else "┘"
    ml = "+" if ascii_mode else "├"
    mr = "+" if ascii_mode else "┤"
    hl = "-" if ascii_mode else "─"
    glyph = "I" if ascii_mode else "∫"

    items = list(weights.items())
    total = sum(max(0, int(v)) for _, v in items)
    ceiling = max(1, len(items)) * max(1, int(max_weight))
    spark = sparkline(history if history is not None else [total], max_val=ceiling, width=8, ascii_mode=ascii_mode)
    dtdt = "SPIKE" if spike else "OK"

    scar_col = C_CRIMSON if scar_decision == "deny" else (C_AMBER if scar_decision == "confirm" else C_GREEN)
    dtdt_col = C_CRIMSON if spike else C_GREEN

    label = f"{glyph} {title}"
    fill_n = max(1, (INNER_W + 2) - 2 - len(label) - 1)
    top = _paint(f"{tl}{hl} ", C_MUTED, color) + _paint(label, C_BONE, color) + _paint(f" {hl * fill_n}{tr}", C_MUTED, color)
    mid = _paint(f"{ml}{hl * (INNER_W + 2)}{mr}", C_MUTED, color)
    bot = _paint(f"{bl}{hl * (INNER_W + 2)}{br}", C_MUTED, color)

    mode_s = str(mode)[:8]
    scar_s = _paint(str(scar_decision)[:7], scar_col, color)
    dtdt_s = _paint(dtdt, dtdt_col, color)
    row_meta = f"{mode_s:<8}  {scar_s}  d/dt:{dtdt_s}"
    row_sum = f"sum {total}/{ceiling:<4}  {_paint(spark, C_CRIMSON, color)}"

    lines: List[str] = [
        top,
        _box_row(row_meta, color=color, ascii_mode=ascii_mode),
        _box_row(row_sum, color=color, ascii_mode=ascii_mode),
        mid,
    ]

    echo_map = echoes or {}
    for name, raw_w in items:
        w = max(0, int(raw_w))
        e_val = int(echo_map.get(name, 0))
        b_col = C_GREEN if w >= max_weight else (C_AMBER if w > 0 else C_MUTED)
        b_txt = bar(w, max_weight=max_weight, width=8, ascii_mode=ascii_mode)
        echo_tag = f" +{e_val}" if e_val > 0 else ""
        row = f"{str(name)[:7]:<7} [{_paint(b_txt, b_col, color)}] {w:>4}{_paint(echo_tag, C_CRIMSON, color)}"
        lines.append(_box_row(row, color=color, ascii_mode=ascii_mode))

    if held_items:
        lines.append(mid)
        for item in held_items[:3]:
            aid = str(item.get("id", "?"))[:8]
            org = str(item.get("organ", "act"))[:7]
            hold_txt = f"hold {aid} ({org}) a|d"
            lines.append(_box_row(_paint(hold_txt, C_AMBER, color), color=color, ascii_mode=ascii_mode))

    lines.append(bot)
    return "\n".join(lines)


def tui_loop(*, color: bool = True, ascii_mode: bool = False) -> None:
    """Interactive Termux loop: prompt text, 'a <id>', 'd <id>', 'm <mode>', 'q'."""
    import integral
    import integral_confirm
    import integral_organs
    import integral_scheduler

    mode = integral_scheduler.get_mode()
    while True:
        try:
            raw = input(f"\n∫[{mode}]> ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not raw or raw in ("q", "quit", "exit"):
            break
        if raw.startswith("m "):
            cand = raw.split(None, 1)[1].strip().lower()
            res = integral_scheduler.set_mode(cand)
            if res.get("ok"):
                mode = res["mode"]
            else:
                print(res.get("error", "invalid mode"))
            continue
        if raw.startswith("a "):
            aid = raw.split(None, 1)[1].strip()
            print(integral_confirm.approve(aid, integral_organs.build_handlers()["kerykon"]))
            continue
        if raw.startswith("d "):
            aid = raw.split(None, 1)[1].strip()
            print(integral_confirm.deny(aid))
            continue

        out = integral.run_command(raw)
        wmap = {
            o: (1000 if o in out.get("executed", {}) else (500 if o in out.get("held", []) else 0))
            for o in ("mneme", "kerykon", "zeux", "cruor", "eikon", "kinesis")
        }
        print(
            render_hud(
                wmap,
                mode=mode,
                scar_decision=str(out.get("scar_decision", "allow")),
                held_items=out.get("queued", []),
                color=color,
                ascii_mode=ascii_mode,
            )
        )


def selftest() -> int:
    for asc in (False, True):
        hud = render_hud(
            {"mneme": 1000, "kerykon": 500, "zeux": 1000, "cruor": 0, "eikon": 0, "kinesis": 750},
            scar_decision="confirm",
            mode="balanced",
            history=[1000, 1500, 2000, 2750, 3250],
            echoes={"mneme": 250},
            spike=False,
            held_items=[{"id": "7f3a1c20", "organ": "kerykon"}],
            color=False,
            ascii_mode=asc,
        )
        widths = {len(_strip_ansi(ln)) for ln in hud.splitlines()}
        if widths != {INNER_W + 4}:
            print(f"WIDTH MISMATCH (ascii={asc}): {widths}\n{hud}", file=sys.stderr)
            return 0
        if "kinesis" not in hud or "7f3a1c20" not in hud or "+250" not in hud:
            return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) == 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1

    no_color = "--no-color" in argv or not sys.stdout.isatty()
    ascii_mode = "--ascii" in argv
    if "--tui" in argv:
        tui_loop(color=not no_color, ascii_mode=ascii_mode)
        return 0

    print(
        render_hud(
            {"mneme": 1000, "kerykon": 500, "zeux": 1000, "cruor": 0, "eikon": 0, "kinesis": 750},
            scar_decision="confirm",
            mode="balanced",
            history=[1000, 1500, 2000, 2750, 3250],
            echoes={"mneme": 250},
            spike=False,
            held_items=[{"id": "7f3a1c20", "organ": "kerykon"}],
            color=not no_color,
            ascii_mode=ascii_mode,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
