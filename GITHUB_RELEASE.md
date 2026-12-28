# Integral (`∫`)

> "Integrate what is needed. Carve away what is not."

The strictly **versionless**, zero-dependency counterpart to **Scar** (`−`) — built on pure integer math in **Titanium** (`.ti`), freestanding zero-`malloc` **C11**, and stdlib **Python 3**. Runs across Linux, macOS, Windows, Raspberry Pi, Android/Termux, and bare-metal MCUs (ESP32, STM32, RP2040).

## Verified State

- **114** tracked files verified in `MANIFEST.sha256`
- **80/80** checks passing via `make test` (`1`)
- **13/13** C11 binaries clean under **ASan + UBSan** (`make sanitize`) and `-std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -Wpedantic`
- **0** invariant audit issues (`integral_audit.py`: stdlib-only Python, zero hardcoded `/tmp/` literals, versionless docs)
- **0.47 ns/plan** core routing benchmark (`integral_bench.c`)

## Highlights

- **Self-Evolution, RSI & Red-Teaming**: `integral_grow.py`, `integral_rsi.py`, `integral_propose.py` (LLM proposal hook for **Zeux** / **Kerykon** with mandatory red-team gating), `integral_adversary.py` (10-payload adversarial edge-case red-teamer, starter skills verified `1000/1000`), `integral_pulse.py` (SHA-256 hash-chained heartbeat), `integral_genome.py` (sealed cross-device skill export/import), and `integral_evolve_report.py` (JSON & zero-CDN HTML snapshot).
- **Bounded Sub-Bot Swarm**: `integral_subbot.py` (`MAX_SUBBOTS=8`, `MAX_DEPTH=1`, HMAC lease, integer energy budget, `estop-all`), `integral_subbot_bus.py` (HMAC-SHA256 signed bus with TTL expiry and automatic global E-stop broadcast), and `integral_swarm_mission.py` (`scout -> planner -> guardian`).
- **Freestanding C11 Robotics Stack**: `integral_rover_node.c` (100 Hz closed-loop simulation), `integral_diffdrive.h` (proportional desaturation + coupled fault stop), `integral_actuator.h` (watchdog + PID integrator flush on fault), `integral_pid.h` (fixed-point, anti-windup, derivative-on-measurement), and `integral_watchdog.h` + `integral_watchdog.py` (bit-exact Python parity mirror).
- **Ecosystem & Security**: `integral_shield.py`, `integral_vault.py`, `integral_sync.py`, `integral_micro_memory.py`, `integral_self_improve.py`, `integral_preflight.py`, and `integral_showcase.py`.

## Quick Start

```sh
git clone https://github.com/rezuca/integral.git
cd integral
make manifest
make test
make sanitize
python3 integral.py showcase
```

## Safety Note

Software watchdogs, E-stops, and sandboxes supplement — never replace — physical hardware kill switches, BMS/fuse protection, or OS-level container isolation (**Argon**). Self-evolution, RSI, and sub-bots can never modify `scar_decision`, `estop`, `stop_mm`, or `shield_enabled`.

MIT License — Copyright (c) 2026 Rishad Alam (`rezuca`).
