# Integral (∫) — System Architecture

> "Integrate what is needed. Carve away what is not."

Integral (`∫`) is the strictly **versionless**, zero-dependency counterpart to **Scar** (`−`), built on pure integer math in **Titanium** (`.ti`), freestanding zero-`malloc` **C11**, and stdlib **Python 3**.

## Layer Map

1. **Core Policy & Security**
   - `integral_router.ti`, `integral_bridge.c`, `integral_bench.c` — pure-integer routing core (`0.47 ns/plan`).
   - `integral_shield.py`, `integral_security.py`, `integral_hardening.py`, `integral_confirm.py`, `integral_vault.py`, `integral_sync.py`.
   - `integral_audit.py` — AST invariant auditor (stdlib-only, zero `/tmp/` literals, versionless docs, manifest integrity).
   - `integral_verify.py` + `MANIFEST.sha256` — SHA-256 verification across all tracked files.

2. **Memory, Self-Evolution & RSI**
   - `integral_micro_memory.py` (`remember`, `recall`, `forget`) — exact micro-facts with conflict-preserving history.
   - `integral_self_improve.py` (`tune`) — bounded, reversible integer parameter tuner.
   - `integral_grow.py` (`grow`) — AST-vetted, isolated `python3 -I` micro-skill engine with SHA-256 tamper checks, rollback archive, and auto-quarantine.
   - `integral_rsi.py` (`rsi`, `rsi-status`) — bounded meta-adaptive Recursive Self-Improvement loop with AST simplification/compaction and lineage tracking.
   - `integral_propose.py` (`propose`) — LLM proposal hook for **Zeux** / **Kerykon** with mandatory `redteam` gating.
   - `integral_adversary.py` (`redteam`) — 10-payload adversarial edge-case red-teamer inside `python3 -I`.
   - `integral_pulse.py` (`pulse`, `pulse-verify`) — unified SHA-256 hash-chained self-evolution heartbeat.
   - `integral_genome.py` (`genome export|import`) — sealed cross-device skill genome portability.
   - `integral_evolve_report.py` (`evolve-report`) — JSON & zero-CDN obsidian+crimson HTML snapshot.

3. **Bounded Sub-Bot Swarm**
   - `integral_subbot.py` (`subbot`) — least-privilege spawner (`MAX_SUBBOTS=8`, `MAX_DEPTH=1`, HMAC lease, energy budget, skill allowlist, `estop-all`).
   - `integral_subbot_bus.py` (`bus`) — HMAC-SHA256 signed message bus (`telemetry`, `task`, `result`, `alert`, `estop`) with TTL expiry and automatic global E-stop propagation.
   - `integral_swarm_mission.py` (`swarm-demo`) — coordinated `scout -> planner -> guardian` mission runner.

4. **Freestanding C11 Robotics Stack (Zero-`malloc`, Zero-`libc`, Pure Integer)**
   - Control chain: `integral_quadrature.h` → `integral_diffdrive.h` → `integral_actuator.h` → `integral_pid.h` + `integral_watchdog.h` → `integral_rover_node.c`.
   - Python parity mirrors: `integral_watchdog.py` (bit-exact `integral_watchdog.h`), `integral_can.py` (bit-exact `integral_can.h`).
   - Motion, perception & MCU: `integral_motion_profile.h`, `integral_stepper.h`, `integral_fusion.h`, `integral_arm.h`, `integral_mcu_node.c`, `integral_mcu_firmware.c`, `integral_esp32_glue.ino`.
   - Autonomy & simulation: `integral_slam.py`, `integral_dwa.py`, `integral_fleet.py`, `integral_mission.py`, `integral_sim.py`, `integral_serial.py`, `integral_voice.py`, `integral_fuzz.py`.

5. **CLI, Interfaces & Readiness**
   - `integral.py` — unified entry point across all subsystems.
   - `integral_preflight.py` (`preflight`) — one-command audit, fuzz, sim, ecosystem, Termux:API, and serial scan.
   - `integral_glyph.py`, `integral_server.py`, `integral_webhook.py`, `integral_mcp.py`, `integral_console.html`, `integral_sim_ui.html`.

## Quick Verification

```sh
make manifest
make test
make sanitize
python3 integral.py preflight
python3 integral.py pulse --gens 1
python3 integral.py swarm-demo
```

## Immutable Safety Boundaries

- Self-evolution, RSI, LLM proposals, and sub-bots can never mutate `scar_decision`, `estop`, `stop_mm`, or `shield_enabled`.
- Software watchdogs and E-stops supplement — never replace — physical hardware kill switches and BMS/fuse protection.
