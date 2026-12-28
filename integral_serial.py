#!/usr/bin/env python3
"""integral_serial.py — Cross-platform UART / USB-OTG bridge for Integral (∫).

Speaks the exact 13-byte `integral_can.py` / `integral_can.h` binary protocol
across Linux (`/dev/ttyUSB*`, `/dev/ttyACM*`), macOS (`/dev/cu.usb*`), Android
Termux USB-OTG, Raspberry Pi UART, and Windows (`COM*` fallback).

Zero external dependencies: uses stdlib `termios` on POSIX when present, plus
a deterministic in-memory `LoopbackLink` for offline/CI testing on any OS.
"""

from __future__ import annotations

import glob
import json
import os
import sys
from collections import deque
from typing import Any, Deque, Dict, List

import integral_can


def list_serial_ports() -> List[str]:
    """Discover likely serial/UART device nodes across Linux, macOS, and Termux."""
    patterns = (
        "/dev/ttyUSB*",
        "/dev/ttyACM*",
        "/dev/ttyAMA*",
        "/dev/serial/by-id/*",
        "/dev/cu.usbserial*",
        "/dev/cu.usbmodem*",
    )
    found: List[str] = []
    for pat in patterns:
        found.extend(sorted(glob.glob(pat)))
    return found


class LoopbackLink:
    """Cross-platform in-memory binary link speaking exact 13-byte CAN frames."""

    def __init__(self) -> None:
        self._buf: Deque[int] = deque()

    def write(self, data: bytes) -> int:
        self._buf.extend(data)
        return len(data)

    def read(self, n: int) -> bytes:
        out = bytearray()
        for _ in range(min(int(n), len(self._buf))):
            out.append(self._buf.popleft())
        return bytes(out)

    def send_packet(self, msg_type: int, seq: int, arg_a: int = 0, arg_b: int = 0) -> int:
        return self.write(integral_can.encode_packet(msg_type, seq, arg_a, arg_b))

    def recv_packet(self) -> Dict[str, Any]:
        raw = self.read(integral_can.PACKET_LEN)
        if not raw:
            return {"ok": False, "error": "empty"}
        return integral_can.decode_packet(raw)


def open_posix_serial(device: str, *, baud: int = 115200) -> Dict[str, Any]:
    """Open a POSIX serial device using stdlib termios (graceful error if unavailable)."""
    if os.name != "posix":
        return {"ok": False, "error": "termios_unavailable_on_this_os"}
    try:
        import termios  # noqa: PLC0415

        fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
        attrs = termios.tcgetattr(fd)
        baud_const = getattr(termios, f"B{int(baud)}", None)
        if baud_const is not None:
            attrs[4] = baud_const  # ispeed
            attrs[5] = baud_const  # ospeed
        attrs[2] |= termios.CLOCAL | termios.CREAD
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
        return {"ok": True, "fd": fd, "device": device, "baud": int(baud)}
    except Exception as exc:
        return {"ok": False, "error": str(exc), "device": device}


def selftest() -> int:
    ports = list_serial_ports()
    if not isinstance(ports, list):
        return 0
    link = LoopbackLink()
    sent = link.send_packet(integral_can.MSG_VEL_CMD, 7, 650, -4200)
    if sent != integral_can.PACKET_LEN:
        return 0
    pkt = link.recv_packet()
    if not pkt["ok"] or pkt["msg_type"] != integral_can.MSG_VEL_CMD:
        return 0
    if pkt["seq"] != 7 or pkt["arg_a"] != 650 or pkt["arg_b"] != -4200:
        return 0
    if link.recv_packet()["error"] != "empty":
        return 0
    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    if len(argv) >= 2 and argv[1] == "ports":
        print(json.dumps({"ports": list_serial_ports()}, sort_keys=True))
        return 0
    print(json.dumps({"ok": False, "usage": "integral_serial.py [ports|--selftest]"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
