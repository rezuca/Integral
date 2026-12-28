#!/usr/bin/env python3
"""integral_can.py — Compact CAN-style binary bus codec with CRC-8 for Integral (∫).

Zero external deps, pure integer bit-math CRC-8/SMBUS (poly 0x07):
  Packet layout (13 bytes, little-endian):
    [0]     magic    = 0xA5
    [1]     msg_type = 0x01 HEARTBEAT | 0x02 VEL_CMD | 0x03 ODOM | 0x04 BATT | 0xFF ESTOP
    [2..3]  seq      = uint16
    [4..7]  arg_a    = int32
    [8..11] arg_b    = int32
    [12]    crc8     = CRC-8/SMBUS over bytes [0..11]
"""

from __future__ import annotations

import json
import struct
import sys
from typing import Any, Dict, List

MAGIC = 0xA5
MSG_HEARTBEAT = 0x01
MSG_VEL_CMD = 0x02
MSG_ODOM = 0x03
MSG_BATT = 0x04
MSG_ESTOP = 0xFF

VALID_TYPES = frozenset({MSG_HEARTBEAT, MSG_VEL_CMD, MSG_ODOM, MSG_BATT, MSG_ESTOP})
PACKET_STRUCT = struct.Struct("<BBHii")
PACKET_LEN = PACKET_STRUCT.size + 1  # 12 + 1 CRC = 13 bytes


def crc8_smbus(data: bytes) -> int:
    """Standard CRC-8/SMBUS (polynomial 0x07) using pure integer bit ops."""
    crc = 0
    for byte in data:
        crc ^= byte
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def encode_packet(msg_type: int, seq: int, arg_a: int = 0, arg_b: int = 0) -> bytes:
    mt = int(msg_type) & 0xFF
    if mt not in VALID_TYPES:
        raise ValueError(f"unsupported msg_type: 0x{mt:02x}")
    header = PACKET_STRUCT.pack(MAGIC, mt, int(seq) & 0xFFFF, int(arg_a), int(arg_b))
    return header + bytes((crc8_smbus(header),))


def decode_packet(raw: bytes) -> Dict[str, Any]:
    if len(raw) != PACKET_LEN:
        return {"ok": False, "error": "invalid_length", "expected": PACKET_LEN, "got": len(raw)}
    header = raw[:-1]
    rx_crc = raw[-1]
    if crc8_smbus(header) != rx_crc:
        return {"ok": False, "error": "crc_mismatch"}
    magic, mt, seq, arg_a, arg_b = PACKET_STRUCT.unpack(header)
    if magic != MAGIC:
        return {"ok": False, "error": "bad_magic"}
    if mt not in VALID_TYPES:
        return {"ok": False, "error": "unknown_msg_type"}
    return {
        "ok": True,
        "msg_type": mt,
        "seq": seq,
        "arg_a": arg_a,
        "arg_b": arg_b,
        "crc": rx_crc,
    }


def selftest() -> int:
    # 1. VEL_CMD round-trip (negative angular speed supported via signed int32)
    pkt = encode_packet(MSG_VEL_CMD, 42, 850, -15000)
    if len(pkt) != PACKET_LEN:
        return 0
    dec = decode_packet(pkt)
    if not dec["ok"] or dec["msg_type"] != MSG_VEL_CMD or dec["seq"] != 42:
        return 0
    if dec["arg_a"] != 850 or dec["arg_b"] != -15000:
        return 0

    # 2. Single-bit flip must fail CRC check
    corrupted = bytearray(pkt)
    corrupted[5] ^= 0x01
    if decode_packet(bytes(corrupted))["error"] != "crc_mismatch":
        return 0

    # 3. Truncation must fail length check
    if decode_packet(pkt[:-2])["error"] != "invalid_length":
        return 0

    # 4. ESTOP packet round-trip
    ep = decode_packet(encode_packet(MSG_ESTOP, 99, 1, 0))
    if not ep["ok"] or ep["msg_type"] != MSG_ESTOP or ep["arg_a"] != 1:
        return 0

    return 1


def main(argv: List[str]) -> int:
    if len(argv) >= 2 and argv[1] == "--selftest":
        ok = selftest()
        print(ok)
        return 0 if ok == 1 else 1
    print(json.dumps({"ok": False, "usage": "integral_can.py --selftest"}, sort_keys=True))
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
