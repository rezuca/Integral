# Integral (`∫`) — Cross-Platform Deployment Guide

**Integral** runs anywhere with **Python 3** (stdlib only) and an optional **C11 compiler** (`cc`, `gcc`, or `clang`) — no cloud, no third-party packages, and no version lock-in.

## 1. Linux, macOS, and Raspberry Pi

```sh
git clone https://github.com/rezuca/integral.git
cd integral
make test
make sanitize
python3 integral.py init balanced
python3 integral.py connect --write
```

Source your discovered local ecosystem bindings:

```sh
set -a; . ./.env.local; set +a
python3 integral.py status
python3 integral.py hud
```

### USB / UART Robot Bus

```sh
python3 integral_serial.py ports
```

Common device paths:
- **Linux / Raspberry Pi:** `/dev/ttyUSB0`, `/dev/ttyACM0`, `/dev/ttyAMA0`
- **macOS:** `/dev/cu.usbserial-*`, `/dev/cu.usbmodem*`

## 2. Windows (PowerShell)

All pure-Python modules work out of the box on Windows:

```powershell
python integral.py init balanced
python integral.py --selftest
python integral_sim.py
python integral_shield.py scan "check input safety"
python integral.py hud --no-color --ascii
```

For the C11 binaries (`integral_bridge`, `integral_mcu_node`, `integral_fusion_test`, `integral_can_test`), compile with MSYS2/MinGW or Clang using `-std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O2`.

## 3. Android / Termux

```sh
pkg install python clang make
python3 integral.py init balanced
./setup_termux_widgets.sh
python3 integral_glyph.py --tui
```

Optional background heartbeat with `Termux:API`:

```sh
python3 integral.py tick --idle --charging
```

## 4. Bare-Metal MCUs (ESP32, STM32, RP2040)

Drop these freestanding, zero-`malloc`, zero-float headers straight into your firmware project:
- `integral_can.h` — 13-byte little-endian CAN-style bus codec with `CRC-8/SMBUS` (byte-identical to `integral_can.py`)
- `integral_fusion.h` — integer IMU complementary filter, fixed-point `1D` Kalman filter, and kinematic velocity safety envelope
- `integral_arm.h` — zero-`sqrt` 2-link arm reachability & velocity-limited joint step
- `integral_robotics.h` — latching software E-stop, integer PID, watchdog, telemetry ring
- `integral_mcu_node.c` — complete single-file reference control loop

> Hardware note: Software E-stops and velocity envelopes supplement — never replace — a physical hardware kill switch.

## 5. Titan OS & QEMU

Export the zero-`libc` policy header and include it in your kernel build:

```sh
python3 integral.py titan-export integral_titan_policy.h
```

## 6. Interactive Web Console & Robotics Visualizer

Open either zero-CDN HTML file directly in any desktop or mobile browser:
- `integral_console.html` — Live / Sim obsidian + crimson console (`python3 integral_server.py`)
- `integral_sim_ui.html` — Interactive A* grid, obstacle toggling, live velocity clamp, E-stop latch, and 13-byte CAN packet readout

## 7. Zero-Trust Vault & Ecosystem Sync

```sh
export INTEGRAL_VAULT_PASS="use-a-strong-passphrase"
python3 integral.py vault set NEMA_SECRET "your-shared-secret"
python3 integral.py vault list
python3 integral.py verify
```
