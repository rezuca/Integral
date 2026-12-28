# Integral Intelligence (`∫`)

**A Deterministic, Zero-Dependency Architecture for Bounded AI and Robotics**

*Author: Rishad Alam (`rezuca`)*
*License: MIT*
*Oath: "Integrate what is needed. Carve away what is not."*

---

## Abstract

Modern AI and robotics stacks routinely combine floating-point heuristics, opaque cloud services, heavy runtime dependencies, and unconstrained tool execution. That combination makes systems expensive to run at the edge, hard to verify, and unsafe to attach to physical actuators.

**Integral Intelligence (`∫`)** introduces a minimal, complementary paradigm to **Subtractive Intelligence (`−`)** (exemplified by **Scar**). Where *Subtractive Intelligence* carves away disallowed actions through strict boundaries, *Integral Intelligence* accumulates only the signal, memory, and compute organs a moment genuinely earns — strictly inside a deterministic integer energy ceiling.

The reference implementation spans **C11** (zero-`malloc`, zero-`libc` headers for bare-metal MCUs and kernels), **Titanium (`.ti`)** (pure-integer routing policy), **Python 3** (stdlib only), and zero-CDN **HTML/JS** interfaces. It operates identically across Linux, macOS, Windows, Raspberry Pi, Android/Termux, microcontrollers (ESP32, STM32, RP2040), and bare-metal **Titan OS**.

---

## 1. The Dual Paradigm: `∫` and `−`

| Dimension | Integral Intelligence (`∫`) | Subtractive Intelligence (`−`) |
| --- | --- | --- |
| Role | Accumulate & coordinate capability | Carve away risk & enforce boundaries |
| Core Question | *Which organs does this moment earn?* | *What must never be allowed to happen?* |
| Failure Mode | Honest degradation (offline organ drops to `0`) | Fail-closed denial (`confirm` or `deny`) |
| Math Domain | Pure fixed-point integers (`0 / 250 / 500 / 750 / 1000`) | Pure integer policy verdicts |

Neither paradigm is sufficient alone. An unconstrained integrator spirals; a pure subtractor acts on nothing. Together they form a bounded loop: **Integral** proposes the smallest sufficient set of organs, and **Scar** gates every external or physical side effect before execution.

---

## 2. Five Design Laws

1. **Lazy by nature**: Wake only the organs a moment earns. Idle organs stay at weight `0`.
2. **Bounded by subtraction**: Every external action, untrusted share, or actuator command crosses **Scar** and the zero-trust shield first.
3. **One memory, small reads**: **Mneme** holds durable state; organs remain stateless workers.
4. **Honest degradation**: Missing binaries, disconnected buses, or unavailable sensors drop cleanly to `0` without crashing the loop.
5. **Converge, never spiral**: Total active energy remains strictly bounded beneath an explicit integer asymptote ceiling (`5000` default across organs).

---

## 3. Architecture

```text
Inputs (CLI / Thal / Voice / Sensors / Webhooks / MCP)
  │
  ▼
Zero-Trust Shield (`integral_shield.py`)
  ├── Injection, shell-smuggling & invisible/bidi Unicode guard
  ├── Scoped single-use HMAC-SHA256 capabilities + replay blocking
  └── Auto-lockdown breaker on repeated violations
  │
  ▼
Policy & Routing (`integral_router.ti` + `integral_bridge.c`)
  ├── Pure-integer organ weights (no float, no `/`, no `%`)
  ├── Dual-dial mode (`explorer` | `balanced` | `monk`)
  └── Scar taint gate (`allow` | `confirm` | `deny`)
  │
  ▼
Stateless Organs & Robotics Actuators
  ├── AI/Media: Mneme · Zeux · Cruor · Eikon · Kinesis · Kerykon
  ├── Robotics: SLAM · A* · DWA · 2-Link Arm · IMU/Kalman · Behavior Tree
  └── Wire Bus: 13-byte CAN-style CRC-8 codec (`integral_can.py` / `integral_can.h`)
```

---

## 4. Robotics & Bare-Metal Determinism

Every real-time robotics primitive is implemented with **pure integer arithmetic** so behavior is bit-exact across `x86_64`, ARM64, and microcontroller targets:

- **Wire Protocol (`integral_can.py` / `integral_can.h`)**: 13-byte little-endian packet (`0xA5` magic, `msg_type`, `uint16 seq`, `int32 arg_a`, `int32 arg_b`, `CRC-8/SMBUS` poly `0x07`). Python and C11 implementations are verified byte-for-byte identical:
  ```text
  PY: a5022a005203000068c5ffff56
  C : a5022a005203000068c5ffff56
  ```
- **Sensor Fusion & Safety (`integral_fusion.h` / `integral_sensor_fusion.py`)**: Complementary IMU attitude filter (millidegrees), fixed-point `1D` Kalman filter (`×1000`), 8-sector obstacle map, and kinematic velocity envelope that smoothly scales forward speed down inside `slow_mm` and clamps to `0` at `stop_mm`.
- **Mapping & Local Planning (`integral_slam.py` / `integral_dwa.py` / `integral_motion.py`)**: Pure-integer Bresenham raycasting with clamped log-odds occupancy cells (`[-127, +127]`), Manhattan A* pathfinding, and Dynamic Window local arc evaluation using integer trigonometric lookup tables (`sin_1000` / `cos_1000`).
- **Manipulation (`integral_arm.py` / `integral_arm.h`)**: Zero-`sqrt` squared-distance 2-link arm reachability, joint limit clamping in millidegrees, and velocity-limited trajectory stepping.
- **Mission Control & Fleet Telemetry (`integral_mission.py` / `integral_fleet.py` / `integral_mcu_node.c`)**: Deterministic Behavior Tree with `SafetyGuard` (E-stop, battery floor, **Scar** `deny`), differential-drive odometry, SHA-256 hash-chained black-box flight recorder, and a unified zero-`malloc` C11 MCU node that fails closed to `ESTOP` on corrupt bus frames.

> **Hardware Safety Principle**: Software E-stops, watchdogs, and velocity envelopes supplement — and never replace — a physical hardware kill switch on real motors and actuators.

---

## 5. Security Model

Integral assumes no software can truthfully be called "unhackable"; OS kernels, physical access, and leaked passphrases remain outside the application boundary. Within that boundary, Integral enforces layered, fail-closed defenses using only standard-library cryptography:

- **Default-deny taint gating** prevents external/untrusted inputs (e.g., share-sheet links) from auto-executing privileged actions.
- **Prompt-injection & smuggling scanner** rejects control/bidi Unicode characters and shell metacharacters live inside `integral.py:run_command` before any organ wakes.
- **Sealed secret envelopes** (`integral_shield.py` / `integral_vault.py` / `integral_sync.py`) derive keys via `PBKDF2-HMAC-SHA256` (`120,000` iterations) with Encrypt-then-MAC authentication (`INT-SHIELD:`) and constant-time tag verification.
- **Hash-chained audit logs** record security violations and trip an automatic lockdown after repeated replay, forgery, or scope-mismatch attempts.

---

## 6. Verified Engineering Properties

All measurements below are produced directly by the repository's automated scripts and CI workflow (`.github/workflows/ci.yml`):

| Verification Metric | Result |
| --- | --- |
| Automated selftest suite (`make test`) | **60 / 60** checks printing `1` |
| C11 strict build (`-std=c11 -Wall -Wextra -Wshadow -Wundef -Werror`) | **8 / 8** binaries clean |
| Sanitizers (`make sanitize` — ASan + UBSan) | **8 / 8** binaries clean |
| Core C11 router micro-benchmark (`integral_bench.c`, 1M iterations) | **0.47 ns / plan** |
| Deterministic fuzz & fault-injection suite (`integral_fuzz.py`) | **1,300 / 1,300** cases passing |
| Python ↔ C11 CAN packet wire parity | **Exact byte-for-byte match** |
| Third-party Python dependencies (`integral_audit.py`) | **0** (`52` Python files checked) |
| Hardcoded `/tmp/` literals (`integral_audit.py`) | **0** |
| Release integrity (`MANIFEST.sha256`) | All tracked files SHA-256 verified |

---

## 7. Open Adoption

Integral is MIT-licensed and intentionally **versionless** so engineers can adopt individual headers (`integral_can.h`, `integral_fusion.h`, `integral_arm.h`), the zero-`libc` **Titan OS** policy export (`integral_titan_policy.h`), or the full runtime without dependency trees or platform lock-in.

```sh
git clone https://github.com/rezuca/integral.git
cd integral
make sanitize
make test
python3 integral_audit.py
```

*Integrate what is needed. Carve away what is not.*
