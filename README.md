

# Integral (`∫`)

[[https://img.shields.io/badge/GitHub-rezuca-e62243?style=flat-square&labelColor=18181b]](https://github.com/rezuca)
[[https://img.shields.io/badge/Instagram-%40rezuca-18181b?style=flat-square&labelColor=27272a]](https://www.instagram.com/rezuca)
[[https://img.shields.io/badge/YouTube-%40rezuca-18181b?style=flat-square&labelColor=27272a]](https://www.youtube.com/@rezuca)
[[https://img.shields.io/badge/Hugging%20Face-rezuca-18181b?style=flat-square&labelColor=27272a]](https://huggingface.co/rezuca)
[[https://img.shields.io/badge/Titanium-.ti%20Pure%20Int-18181b?style=flat-square&labelColor=27272a]](#1-policy-routing--security)
[[https://img.shields.io/badge/C11-Zero--Malloc-18181b?style=flat-square&labelColor=27272a]](#4-freestanding-c11-robotics)
[[https://img.shields.io/badge/Python-Stdlib%20Only-18181b?style=flat-square&labelColor=27272a]](#verified-status)
[[https://img.shields.io/badge/Deps-Zero-18181b?style=flat-square&labelColor=27272a]](#verified-status)
[[https://img.shields.io/badge/ASan%2FUBSan-13%2F13%20Clean-18181b?style=flat-square&labelColor=27272a]](#verified-status)
[[https://img.shields.io/badge/License-MIT-18181b?style=flat-square&labelColor=27272a]](#license)

[GitHub](https://github.com/rezuca)
[Instagram](https://www.instagram.com/rezuca)
[YouTube](https://www.youtube.com/@rezuca)
[Hugging Face](https://huggingface.co/rezuca)
[](#1-policy-routing--security)
[](#4-freestanding-c11-robotics)
[](#verified-status)
[](#verified-status)
[](#verified-status)
[](#license)

**Integral** is an offline-first, pure-integer AI orchestration and zero-`malloc` C11 robotics runtime built by [Rezuca](https://github.com/rezuca). Pairing a lightweight **Titanium** (`.ti`) routing core with freestanding C11 control headers and stdlib **Python 3**, it wakes only the exact specialist organ a moment needs — from Linux and Android/Termux down to bare-metal ESP32, STM32, and RP2040 microcontrollers.

## Why Integral

- **Wakes only what you need** — coordinates *Zeux* (reasoning), *Mneme* (memory), *Cruor* (voice), *Eikon* (images), *Kinesis* (video), and *Kerykon* (actions) under a hard RAM concurrency budget.
- **Bounded by Scar (`−`)** — every external action is checked before execution and graded as `allow` (`1000`), `confirm` (`500`, held for you), or `deny` (`0`).
- **Pure integer, zero bloat** — zero `/`, zero `%`, and zero `float` in the Titanium policy kernel and C11 robotics headers; zero third-party Python dependencies.
- **Self-evolving behind hard gates** — local micro-skills run inside isolated `python3 -I` subprocesses, must pass AST checks and 10-payload adversarial red-teaming, and record every change in a SHA-256 hash-chained `pulse_log.jsonl`.
- **Safe multi-bot swarms** — least-privilege sub-bots enforce `MAX_SUBBOTS=8`, `MAX_DEPTH=1`, HMAC-signed leases, TTL-expiring messages, and instant global `estop-all`.
- **Real C11 robotics stack** — freestanding headers for encoders, PID, 4-channel watchdogs, actuators, differential drive, CAN packets, sensor fusion, steppers, and ESP32 rover firmware.

## Verified Status

| Check | Result |
| :--- | :--- |
| Tracked files (`MANIFEST.sha256`) | **120** (`0` mismatches) |
| Test suite (`make test`) | **exit `0`** (`79` checks) |
| C11 sanitizers (`make sanitize`) | **13 / 13** ASan + UBSan clean |
| Invariant audit (`integral_audit.py`) | **0** issues (`69` Python files, `9` docs) |
| Core routing benchmark (`integral_bench.c`) | **0.47 ns / plan** |
| Adversarial red-team (`integral_adversary.py`) | **1000 / 1000** on starter skills |
| External Python dependencies | **0** (stdlib only) |

## Quick Start

```sh
git clone https://github.com/rezuca/Integral.git
cd Integral
./install_termux.sh
```

Or run verification manually:

```sh
make manifest
make test
make sanitize
python3 integral.py preflight
python3 integral.py showcase
```

### Environment Variables

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `INTEGRAL_HOME` | Persistent state directory (skills, RSI, sub-bots, logs) | `$TMPDIR/integral_state` |
| `INTEGRAL_NEMA_URL` | Outbound signed Nema event endpoint | `http://127.0.0.1:7331/event` |
| `INTEGRAL_NEMA_SECRET` | Shared HMAC-SHA256 secret for Nema & daemon triggers | `integral-local` |
| `INTEGRAL_LLM_ENDPOINT` | OpenAI-compatible endpoint for `propose` (e.g., Zeux) | unset |
| `INTEGRAL_LLM_MODEL` | Optional model identifier for `propose` | unset |
| `MNEME_LIB_PATH` | Path to native `libmneme.so` shared library | auto-probe |

## How It Works (5 Layers)

See [`ARCHITECTURE.md`](ARCHITECTURE.md) and [`WHITEPAPER.md`](WHITEPAPER.md) for the deeper technical spec.

### 1. Policy, Routing & Security

Decides *which* organ handles a request, protects against hostile inputs, and verifies file integrity.

- `integral_router.ti` — pure-integer **Titanium** routing kernel (zero `/`, zero `%`, zero `float`).
- `integral_bridge.c` & `integral_bench.c` — C11 policy execution bridge (`0.47 ns/plan`).
- `integral_shield.py` — prompt-injection/shell/bidi guard, HMAC-SHA256 single-use capabilities, PBKDF2-HMAC-SHA256 (`120,000` rounds) Encrypt-then-MAC envelopes, and auto-lockdown breaker.
- `integral_vault.py` — atomic `0600` secret storage with rotation.
- `integral_sync.py` — encrypted SHA-256-verified cross-device bundles.
- `integral_audit.py` — AST auditor enforcing stdlib-only imports, zero hardcoded `/tmp/` literals, versionless branding, and valid `MANIFEST.sha256`.
- `integral_verify.py` — SHA-256 manifest generator and verifier.

### 2. Memory, Self-Evolution & RSI

Remembers facts locally, safely builds and optimizes helper skills, red-teams them against edge cases, and logs every heartbeat in a hash chain.

- `integral_micro_memory.py` — exact micro-facts with pure-integer hybrid scoring, conflict-preserving `history`, pinning, and atomic JSON persistence (`remember`, `recall`, `forget`).
- `integral_self_improve.py` — bounded, reversible integer parameter tuner (`slow_mm`, `max_active`, `retry_cooldown_ms`, `pid_kp`).
- `integral_grow.py` — AST-vetted, isolated `python3 -I` micro-skill engine with pure-integer scoring, SHA-256 tamper checks, one-step rollback, and auto-quarantine after 3+ failures above 50%.
- `integral_rsi.py` — bounded meta-adaptive **Recursive Self-Improvement** loop applying safe AST simplifications strictly inside `run()` (`selftest()` frozen), racing candidates in isolation, logging `lineage.jsonl`, and tuning `mutations_per_gen` within `[2, 8]`.
- `integral_propose.py` — LLM-backed skill proposal hook for **Zeux** / **Kerykon** (or any OpenAI-compatible server) with markdown fence extraction and **mandatory `redteam` gating** before promotion.
- `integral_adversary.py` — automated 10-payload adversarial red-teamer (`empty_dict`, `null_fields`, `negative_nums`, `zero_fields`, `huge_ints`, `wrong_types`, `bool_types`, `long_str`, `unicode_bidi`, `empty_list`).
- `integral_pulse.py` — unified evolution heartbeat tying integrity audit, red-team sweep, bounded RSI, and parameter reflection into a SHA-256 hash-chained `pulse_log.jsonl`.
- `integral_genome.py` — portable SHA-256-sealed skill genome export/import with full local AST + red-team re-verification on import.
- `integral_evolve_report.py` — read-only JSON and zero-CDN HTML status snapshot.

### 3. Bounded Sub-Bot Swarm

Delegates small jobs to temporary least-privilege helper bots that can never fork endlessly or exceed their budget.

- `integral_subbot.py` — enforces `MAX_SUBBOTS=8`, `MAX_DEPTH=1`, HMAC-signed leases, explicit skill allowlists, integer energy budgets, and instant global `estop-all`.
- `integral_subbot_bus.py` — HMAC-SHA256 signed local message bus with topic allowlist (`telemetry`, `task`, `result`, `alert`, `estop`), `1024`-byte payload limit, `128`-message queue cap, integer TTL expiration, tamper drop on read, and automatic `estop_all()` propagation on any `estop` broadcast.
- `integral_swarm_mission.py` — end-to-end `scout -> planner -> guardian` choreography executing scoped skills inside `python3 -I` and aborting via global `estop` if energy or risk ceilings are breached.

### 4. Freestanding C11 Robotics

Zero-`malloc`, zero-`libc`, pure-integer C11 headers targeting Linux, Raspberry Pi, and bare-metal MCUs (ESP32, STM32, RP2040). Compiled strictly under `-std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -Wpedantic` and verified ASan + UBSan clean.

| Module | Role |
| :--- | :--- |
| `integral_quadrature.h` | 4x Gray-code encoder decoder with EMI glitch tracking |
| `integral_pid.h` | Fixed-point permille PID (anti-windup, derivative-on-measurement, deadband, slew-rate limit) |
| `integral_watchdog.h` / `.py` | 4-channel supervisor: wrap-safe `0xFFFFFFFF` heartbeat timeout, brownout hysteresis, thermal derate/cutoff, rotor stall (bit-exact Python parity) |
| `integral_actuator.h` | Fuses PID + watchdog; forces PWM `0` and flushes the PID integrator on any fault or E-stop to prevent recovery surge |
| `integral_diffdrive.h` | Dual-wheel chassis mixer with proportional desaturation and coupled fault stop across both wheels |
| `integral_can.h` / `.py` | 13-byte LE packet codec with CRC-8/SMBUS (`0x07`) and exact C11/Python wire parity |
| `integral_fusion.h`, `integral_motion_profile.h`, `integral_stepper.h`, `integral_arm.h` | Sensor fusion, trapezoidal motion profiling, stepper timing, and arm kinematics |
| `integral_rover_node.c` | 100 Hz closed-loop sim (`cruise -> wheel jam -> coupled stop -> manual reset & recovery`) |
| `integral_rover_esp32.ino` | 100 Hz ESP32 + TB6612FNG/L298N differential-drive firmware template with ISR encoders (`D <lin> <ang>`, `STOP`, `RESET`) |

Higher-level navigation, simulation, and fuzzing in pure Python stdlib: `integral_slam.py`, `integral_dwa.py`, `integral_fleet.py`, `integral_mission.py`, `integral_sim.py`, `integral_voice.py`, and `integral_fuzz.py` (1,300 seeded cases).

### 5. Ecosystem, Daemon & Interfaces

- `integral_connect.py` — auto-discovers local binaries (`titanium`, `kerykon`, `zeux`, `cruor`, `eikon`, `kinesis`), `libmneme.so`, `scar_policy.ti`, and Nema (`127.0.0.1:7331`).
- `integral_nema.py` — bidirectional HMAC-SHA256 signed bridge with integer exponential backoff.
- `integral_eco_hook.py` — wires `pulse`, `propose`, and `swarm` into Nema/Kerykon/Zeux with graceful offline fallback.
- `integral_daemon.py` — stdlib localhost listener (`127.0.0.1:7341`) with `GET /health`, `GET /status`, and constant-time HMAC-verified `POST /trigger`.
- `integral_mneme_bridge.py` — `ctypes.CDLL` loader for `libmneme.so` with automatic `HybridMindStore` fallback to `MicroMemory`.
- `integral_glyph.py`, `integral_server.py`, `integral_webhook.py`, `integral_mcp.py`, `integral_console.html`, and `integral_sim_ui.html`.

## CLI Reference

| Command | Description |
| :--- | :--- |
| `python3 integral.py status` | Show policy, organ state, and health summary |
| `python3 integral.py run "<text>"` | Shield-scan input, recall micro-memory, route & execute |
| `python3 integral.py preflight` | Run audit, 1,300-case fuzz, sim dry run, Termux/serial scan |
| `python3 integral.py showcase` | Zero-residue check of pulse, genome, swarm, and watchdog |
| `python3 integral.py grow seed` | Vet, sandbox, and promote starter skills |
| `python3 integral.py grow list` | List active/quarantined skills, scores, and integrity |
| `python3 integral.py grow run <name> '<json>'` | Run a promoted skill inside `python3 -I` |
| `python3 integral.py grow rollback <name>` | Restore the previous archived snapshot |
| `python3 integral.py rsi [skill] --gens N` | Run bounded meta-adaptive RSI optimization rounds |
| `python3 integral.py rsi-status` | Show total RSI generations, promotions, and lineage |
| `python3 integral.py propose <name> <goal> ...` | Draft via LLM/file with mandatory AST + red-team gates |
| `python3 integral.py redteam <skill>` | Run 10 adversarial edge-case payloads against a skill |
| `python3 integral.py pulse [--gens N]` | Run one hash-chained self-evolution heartbeat |
| `python3 integral.py pulse-verify` | Verify the SHA-256 hash chain across `pulse_log.jsonl` |
| `python3 integral.py genome export <file>` | Export active skills + RSI meta into a sealed JSON bundle |
| `python3 integral.py genome import <file>` | Verify digest and re-gate skills before activation |
| `python3 integral.py evolve-report [--redteam] [--html <p>]` | Generate JSON or zero-CDN HTML report |
| `python3 integral.py subbot spawn <n> <role> <csv> <budget>` | Spawn a least-privilege sub-bot (`MAX_SUBBOTS=8`, `MAX_DEPTH=1`) |
| `python3 integral.py subbot run <bot> <skill> '<json>'` | Run an authorized skill within the energy lease |
| `python3 integral.py subbot estop-all` | Halt every active sub-bot and revoke budgets |
| `python3 integral.py bus send <f> <t> <topic> '<json>'` | Publish a signed, TTL-expiring inter-sub-bot message |
| `python3 integral.py bus estop <from> [reason]` | Broadcast `estop` and trigger global `estop_all()` |
| `python3 integral.py swarm-demo` | Execute a full `scout -> planner -> guardian` mission |
| `python3 integral.py eco-pulse [--gens N]` | Run `pulse` and emit signed event to Nema |
| `python3 integral.py eco-trigger '<json>'` | Dispatch an allowlisted inbound Nema/Kerykon trigger |
| `python3 integral.py daemon [--host h] [--port p]` | Start localhost HMAC-verified HTTP trigger server |
| `python3 integral.py remember <e> <k> <v>` | Store an exact micro-fact with conflict history |
| `python3 integral.py recall <query>` | Query micro-memory with pure-integer scoring |
| `python3 integral.py forget <e> <k>` | Remove an obsolete fact from micro-memory |
| `python3 integral.py tune` | Run bounded `SelfImprover` parameter reflection |
| `python3 integral.py verify` | Verify all tracked files against `MANIFEST.sha256` |

## Example: Self-Evolution & Swarm

```sh
python3 integral.py preflight
python3 integral.py showcase

python3 integral.py grow seed
python3 integral.py redteam energy_estimator
python3 integral.py rsi energy_estimator --gens 3 --seed 7

python3 integral.py pulse --gens 1
python3 integral.py pulse-verify
python3 integral.py evolve-report --redteam --html evolve_report.html

python3 integral.py genome export genome.json
python3 integral.py genome import genome.json

python3 integral.py swarm-demo
```

## Ecosystem Integration

| Companion | Role with Integral (`∫`) |
| :--- | :--- |
| **Scar** (`−`) | Boundary policy & veto layer (`allow` / `confirm` / `deny`) |
| **Mneme** | Native `libmneme.so` memory via `ctypes` (`MicroMemory` fallback) |
| **Nema** | HMAC-SHA256 signed event bus (`127.0.0.1:7331`) |
| **Kerykon** | Termux CLI host & trigger caller (`eco-trigger`, `daemon`) |
| **Zeux** | Local LLM skill proposer routed through `integral_propose.py` |
| **Cruor** / **Eikon** / **Kinesis** | Specialist voice, image, and video organs |
| **Thal** | Mobile share-sheet sensory input layer |
| **Argon** | Recommended container isolation for untrusted third-party drafts |
| **Titan OS** | Bare-metal policy export target (`integral_titan_export.py`) |

## Safety Boundaries

1. Self-evolution, RSI, LLM proposals, and sub-bots **never** modify `integral_rsi.py`, `integral_grow.py`, `integral_shield.py`, `integral_policy.py`, or safety gates (`scar_decision`, `estop`, `stop_mm`, `shield_enabled`).
2. `integral_grow.py` runs candidate skills inside isolated `python3 -I` subprocesses with hard timeouts and strict AST allowlists; for untrusted third-party code, pair with OS-level container isolation such as **Argon**.
3. Software watchdogs, E-stops, and thermal/stall guards **supplement — never replace —** physical hardware kill switches, fuses, and BMS protection on real robots.
4. Always compile-check `integral_rover_esp32.ino` in Arduino IDE or PlatformIO before flashing, and adjust pin `#define`s and voltage-divider ratios to match your board.

## License

MIT — Copyright (c) 2026 [rezuca](https://github.com/rezuca).
