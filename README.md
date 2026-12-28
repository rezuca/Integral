<p align="center"><img src="assets/integral_banner.svg" alt="Integral (∫)" width="100%"></p>

# Integral Intelligence (`∫`)

> "Integrate what is needed. Carve away what is not."

**Integral Intelligence (`∫`)** is the mathematical counterpart to **Subtractive Intelligence (`−`)**. Built strictly **versionless**, with pure integer math in **Titanium** (`.ti`), freestanding zero-`malloc` **C11**, and stdlib **Python 3**, it unites planning, memory, self-evolution, bounded sub-bot swarms, and real-time robotics across Linux, macOS, Windows, Raspberry Pi, Android/Termux, and bare-metal MCUs (ESP32, STM32, RP2040).

- **Integral (`∫`)** — wakes only the specialist organs a moment needs (*Zeux*, *Mneme*, *Cruor*, *Eikon*, *Kinesis*, *Kerykon*) under a hard RAM concurrency budget and graded integer pressure weights.
- **Subtractive (`−`)** — *Scar* sets the boundary conditions on every external action before execution (`allow` = `1000`, `confirm` = `500` held, `deny` = `0`).

## Verified State

| Metric | Verified Value |
| :--- | :--- |
| Tracked files (`MANIFEST.sha256`) | **120** (`0` mismatches) |
| Test suite (`make test`) | **exit `0`** (`79` `"1"` assertions) |
| C11 sanitizers (`make sanitize`) | **13 / 13** binaries ASan + UBSan clean |
| Invariant audit (`integral_audit.py`) | **0** issues (`69` Python files, `9` docs) |
| Core routing benchmark (`integral_bench.c`) | **0.47 ns / plan** |
| Adversarial red-team (`integral_adversary.py`) | **1000 / 1000** on starter skills |
| External Python dependencies | **0** (stdlib only) |

## Quick Start

### Termux / Linux (one command)

```sh
git clone https://github.com/rezuca/Integral.git
cd Integral
./install_termux.sh
```

### Manual verification

```sh
make manifest
make test
make sanitize
python3 integral.py preflight
python3 integral.py showcase
```

### Environment variables

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `INTEGRAL_HOME` | Persistent state directory (skills, RSI, sub-bots, logs) | `$TMPDIR/integral_state` |
| `INTEGRAL_NEMA_URL` | Outbound signed Nema event endpoint | `http://127.0.0.1:7331/event` |
| `INTEGRAL_NEMA_SECRET` | Shared HMAC-SHA256 secret for Nema & daemon triggers | `integral-local` |
| `INTEGRAL_LLM_ENDPOINT` | OpenAI-compatible endpoint for `propose` (e.g., Zeux) | unset |
| `INTEGRAL_LLM_MODEL` | Optional model identifier for `propose` | unset |
| `MNEME_LIB_PATH` | Path to native `libmneme.so` shared library | auto-probe |

## Architecture

Integral is organized into five cohesive layers with zero third-party dependencies. See [`ARCHITECTURE.md`](ARCHITECTURE.md) and [`WHITEPAPER.md`](WHITEPAPER.md) for full details.

### 1. Core Policy, Routing & Security

- `integral_router.ti` — pure-integer **Titanium** routing kernel (zero `/`, zero `%`, zero `float`).
- `integral_bridge.c` & `integral_bench.c` — C11 policy execution bridge (`0.47 ns/plan`).
- `integral_shield.py` — prompt-injection/shell/bidi guard, HMAC-SHA256 single-use capabilities, PBKDF2-HMAC-SHA256 (`120,000` rounds) Encrypt-then-MAC envelopes, and auto-lockdown breaker.
- `integral_vault.py` — atomic `0600` secret storage with rotation.
- `integral_sync.py` — encrypted SHA-256-verified cross-device bundles.
- `integral_audit.py` — AST invariant auditor enforcing stdlib-only imports, zero hardcoded `/tmp/` literals, versionless branding, and valid `MANIFEST.sha256`.
- `integral_verify.py` — SHA-256 manifest generator and verifier.

### 2. Memory, Self-Evolution & RSI

- `integral_micro_memory.py` — exact micro-facts with pure-integer hybrid scoring, conflict-preserving `history` list, pinning, and atomic JSON persistence (`remember`, `recall`, `forget`).
- `integral_self_improve.py` — bounded, reversible integer parameter tuner (`slow_mm`, `max_active`, `retry_cooldown_ms`, `pid_kp`).
- `integral_grow.py` — AST-vetted, isolated `python3 -I` micro-skill engine with pure-integer scoring, SHA-256 tamper detection, archived one-step rollback, and auto-quarantine after 3+ failures above 50%.
- `integral_rsi.py` — bounded meta-adaptive **Recursive Self-Improvement** loop applying safe AST simplifications and compaction strictly inside `run()` (keeping `selftest()` frozen), racing candidates in isolation, logging `lineage.jsonl`, and tuning `mutations_per_gen` within `[2, 8]`.
- `integral_propose.py` — LLM-backed skill proposal hook for **Zeux** / **Kerykon** (or any OpenAI-compatible server) with markdown fence extraction and **mandatory `redteam` gating** before promotion.
- `integral_adversary.py` — automated 10-payload adversarial edge-case red-teamer (`empty_dict`, `null_fields`, `negative_nums`, `zero_fields`, `huge_ints`, `wrong_types`, `bool_types`, `long_str`, `unicode_bidi`, `empty_list`).
- `integral_pulse.py` — unified evolution heartbeat tying integrity audit, red-team sweep, bounded RSI, and parameter reflection into a SHA-256 hash-chained `pulse_log.jsonl`.
- `integral_genome.py` — portable SHA-256-sealed skill genome export/import across devices with full local AST + red-team re-verification on import.
- `integral_evolve_report.py` — read-only JSON and zero-CDN obsidian+crimson HTML status snapshot.

### 3. Bounded Sub-Bot Swarm

- `integral_subbot.py` — least-privilege sub-bot spawner enforcing `MAX_SUBBOTS=8`, `MAX_DEPTH=1` (anti-fork-bomb ceiling), HMAC-signed leases, explicit skill allowlists, integer energy budgets, and instant global `estop-all`.
- `integral_subbot_bus.py` — HMAC-SHA256 signed local message bus with topic allowlist (`telemetry`, `task`, `result`, `alert`, `estop`), `1024`-byte payload limit, `128`-message queue cap, integer TTL expiration, tamper drop on read, and automatic `estop_all()` propagation on any `estop` broadcast.
- `integral_swarm_mission.py` — end-to-end `scout -> planner -> guardian` choreography executing scoped skills inside `python3 -I` and aborting via global `estop` if energy or risk ceilings are breached.

### 4. Freestanding C11 Robotics Stack

Every robotics header is pure integer, zero-`malloc`, zero-`libc` C11 compiled strictly under `-std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -Wpedantic` and verified clean under ASan + UBSan.

- `integral_quadrature.h` — 4x Gray-code encoder decoder with EMI glitch tracking.
- `integral_pid.h` — fixed-point permille PID controller with anti-windup clamping, derivative-on-measurement (zero setpoint kick), deadband, saturation, and slew-rate limiting.
- `integral_watchdog.h` — four-channel hardware safety supervisor: wrap-safe command heartbeat timeout, battery brownout with hysteresis, thermal derate/cutoff (tenths of °C), and rotor stall detection.
- `integral_watchdog.py` — bit-exact pure-integer Python parity mirror of `integral_watchdog.h` (including 32-bit `0xFFFFFFFF` wrap-around heartbeat verification).
- `integral_actuator.h` — fuses `integral_pid.h` and `integral_watchdog.h`; any fault forces PWM `0` and flushes the PID integrator to prevent recovery windup surge.
- `integral_diffdrive.h` — dual-wheel chassis controller with proportional desaturation mixing and coupled fault stop (if either wheel faults, both stop and flush immediately).
- `integral_rover_node.c` — end-to-end 100 Hz closed-loop simulation (`cruise -> right-wheel stall jam -> coupled stop -> manual reset & recovery`).
- `integral_rover_esp32.ino` — ready-to-flash 100 Hz ESP32 + TB6612FNG/L298N differential-drive firmware template with ISR quadrature encoders and serial protocol (`D <lin> <ang>`, `STOP`, `RESET`).
- `integral_can.h` & `integral_can.py` — 13-byte LE packet codec with CRC-8/SMBUS (`0x07`) and exact Python/C11 wire parity.
- `integral_fusion.h`, `integral_motion_profile.h`, `integral_stepper.h`, `integral_arm.h`, `integral_slam.py`, `integral_dwa.py`, `integral_fleet.py`, `integral_mission.py`, `integral_sim.py`, `integral_voice.py`, and `integral_fuzz.py` (1,300 seeded cases).

### 5. Ecosystem, Daemon & Interfaces

- `integral_connect.py` — auto-discovers local binaries (`titanium`, `kerykon`, `zeux`, `cruor`, `eikon`, `kinesis`), `libmneme.so`, `scar_policy.ti`, and Nema (`127.0.0.1:7331`).
- `integral_nema.py` — bidirectional HMAC-SHA256 signed bridge with integer exponential backoff.
- `integral_eco_hook.py` — wires `pulse`, `propose`, and `swarm` into Nema/Kerykon/Zeux with graceful offline fallback.
- `integral_daemon.py` — stdlib localhost listener (`127.0.0.1:7341`) with `GET /health`, `GET /status`, and constant-time HMAC-verified `POST /trigger`.
- `integral_mneme_bridge.py` — `ctypes.CDLL` loader for `libmneme.so` plus `HybridMindStore` automatic fallback to `MicroMemory`.
- `integral_glyph.py`, `integral_server.py`, `integral_webhook.py`, `integral_mcp.py`, `integral_console.html`, and `integral_sim_ui.html`.

## CLI Reference

| Command | Description |
| :--- | :--- |
| `python3 integral.py status` | Show current policy, organ state, and health summary |
| `python3 integral.py run "<text>"` | Shield-scan input, recall micro-memory, route & execute |
| `python3 integral.py preflight` | Run audit, 1,300-case fuzz, sim dry run, Termux/serial scan |
| `python3 integral.py showcase` | Zero-residue end-to-end check of pulse, genome, swarm, watchdog |
| `python3 integral.py grow seed` | Vet, sandbox, and promote starter skills (`energy_estimator`, `risk_ranker`) |
| `python3 integral.py grow list` | List active/quarantined skills, scores, and integrity status |
| `python3 integral.py grow run <name> '<json>'` | Invoke a promoted skill inside `python3 -I` |
| `python3 integral.py grow rollback <name>` | Restore the previous archived snapshot of a skill |
| `python3 integral.py rsi [skill] --gens N` | Run bounded meta-adaptive RSI optimization rounds |
| `python3 integral.py rsi-status` | Show total RSI generations, promotions, budget, and lineage |
| `python3 integral.py propose <name> <goal> ...` | Draft via LLM/file with mandatory AST + red-team gates |
| `python3 integral.py redteam <skill>` | Run 10 adversarial edge-case payloads against a skill |
| `python3 integral.py pulse [--gens N]` | Run one hash-chained autonomous self-evolution heartbeat |
| `python3 integral.py pulse-verify` | Verify the SHA-256 hash chain across `pulse_log.jsonl` |
| `python3 integral.py genome export <file>` | Export active skills + RSI meta into a sealed JSON bundle |
| `python3 integral.py genome import <file>` | Verify digest and re-gate skills before local activation |
| `python3 integral.py evolve-report [--redteam] [--html <p>]` | Generate JSON or zero-CDN obsidian+crimson HTML report |
| `python3 integral.py subbot spawn <n> <role> <csv> <budget>` | Spawn a least-privilege sub-bot (`MAX_SUBBOTS=8`, `MAX_DEPTH=1`) |
| `python3 integral.py subbot run <bot> <skill> '<json>'` | Execute an authorized skill within the sub-bot energy lease |
| `python3 integral.py subbot estop-all` | Immediately halt every active sub-bot and revoke budgets |
| `python3 integral.py bus send <f> <t> <topic> '<json>'` | Publish a signed, TTL-expiring inter-sub-bot message |
| `python3 integral.py bus estop <from> [reason]` | Broadcast `estop` and trigger global `estop_all()` |
| `python3 integral.py swarm-demo` | Execute a full `scout -> planner -> guardian` mission |
| `python3 integral.py eco-pulse [--gens N]` | Run `pulse` and emit signed `integral.pulse` event to Nema |
| `python3 integral.py eco-trigger '<json>'` | Dispatch an allowlisted inbound Nema/Kerykon trigger |
| `python3 integral.py daemon [--host h] [--port p]` | Start the localhost HMAC-verified HTTP trigger server |
| `python3 integral.py remember <e> <k> <v>` | Store an exact micro-fact with conflict-preserving history |
| `python3 integral.py recall <query>` | Query micro-memory using pure-integer hybrid scoring |
| `python3 integral.py forget <e> <k>` | Remove an obsolete fact from micro-memory |
| `python3 integral.py tune` | Run bounded, reversible `SelfImprover` parameter reflection |
| `python3 integral.py verify` | Verify every tracked file against `MANIFEST.sha256` |

## Example: Self-Evolution & Swarm

```sh
# 1. One-shot readiness & showcase
python3 integral.py preflight
python3 integral.py showcase

# 2. Grow, red-team, and evolve skills with RSI
python3 integral.py grow seed
python3 integral.py redteam energy_estimator
python3 integral.py rsi energy_estimator --gens 3 --seed 7

# 3. Run a hash-chained evolution heartbeat and inspect HTML report
python3 integral.py pulse --gens 1
python3 integral.py pulse-verify
python3 integral.py evolve-report --redteam --html evolve_report.html

# 4. Export & verify a portable skill genome across devices
python3 integral.py genome export genome.json
python3 integral.py genome import genome.json

# 5. Run a scoped multi-sub-bot mission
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

## Immutable Safety Boundaries

1. Self-evolution, RSI, LLM proposals, and sub-bots **never** modify `integral_rsi.py`, `integral_grow.py`, `integral_shield.py`, `integral_policy.py`, or the immutable safety gates: `scar_decision`, `estop`, `stop_mm`, `shield_enabled`.
2. `integral_grow.py` executes candidate skills inside isolated `python3 -I` subprocesses with hard timeouts and strict AST allowlists; for untrusted third-party code, pair with OS-level container isolation such as **Argon**.
3. Software watchdogs, E-stops, and thermal/stall guards **supplement — never replace —** physical hardware kill switches, fuses, and BMS protection on real robots.
4. Always run a compile check in Arduino IDE or PlatformIO before flashing `integral_rover_esp32.ino` to hardware, and adjust pin `#define`s and voltage-divider ratios to match your exact board.

## Brand Assets

- `assets/integral_banner.svg` — obsidian (`#050505`), bone-white (`#f4f4f5`), crimson (`#e62243`) crosshair-grid GitHub banner.
- `assets/integral_logo.png` — sculpted italic solid black (`#000000`) `∫` mark on pure white (`#FFFFFF`), `1024×1024`, watermark-free.

## Repository Layout

- `integral.py` — unified CLI entry point.
- `Makefile` — `all`, `test`, `sanitize`, `bench`, `manifest`, `clean` targets.
- `MANIFEST.sha256` — SHA-256 integrity manifest covering all 120 tracked files.
- `ARCHITECTURE.md` — five-layer technical system map.
- `WHITEPAPER.md` — formal specification and design rationale.
- `GITHUB_RELEASE.md` — ready-to-paste release notes.
- `install_termux.sh` — one-command Termux / Linux bootstrap.
- `assets/` — SVG banner and black-and-white logo mark.

## License

MIT License — Copyright (c) 2026 Rishad Alam (`rezuca`).

## Troubleshooting

- **Manifest mismatch after editing files**: run `make manifest` to regenerate `MANIFEST.sha256`.
- **Daemon rejects `/trigger` with `401`**: ensure `X-Integral-Signature` matches the HMAC-SHA256 hex digest of the raw JSON body using `INTEGRAL_NEMA_SECRET`.
- **Nema offline during `eco-pulse`**: expected graceful fallback — `nema.offline_fallback` reports `true` while the local `pulse_log.jsonl` hash chain still records cleanly.


## Troubleshooting

- **Manifest mismatch after editing files**: run `make manifest` to regenerate `MANIFEST.sha256`.
