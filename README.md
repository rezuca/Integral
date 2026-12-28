<p align="center"><img src="assets/integral_banner.svg" alt="Integral (∫)" width="100%"></p>

# Integral Intelligence (`∫`)

![Integral Intelligence cover](integral_cover.png)

A little bit of everything, integrated into one mind.

**Integral Intelligence (`∫`)** is the mathematical counterpart to **Subtractive Intelligence (`−`)**:

- **Integral (`∫`)** — wakes only the specialist organs a moment needs (*Zeux*, *Mneme*, *Cruor*, *Eikon*, *Kerykon*) under a hard RAM concurrency budget and graded integer pressure weights.
- **Subtractive (`−`)** — *Scar* sets the boundary conditions on every external action before execution (`allow` = `1000`, `confirm` = `500` held, `deny` = `0`).

## Quick Start (Termux / Linux)

```sh
sh setup_termux.sh
```

Or run the full verification suite directly:

```sh
make test
```

All 82 checks print `1` on success (`MANIFEST.sha256` covers 111 files). See [`WHITEPAPER.md`](WHITEPAPER.md) for the formal engineering specification and verification results.

## CLI Commands

```sh
python3 integral.py status
python3 integral.py doctor
python3 integral.py run "remember my note and send an email"
python3 integral.py plan "draw a logo and read aloud my design"
python3 integral.py held
python3 integral.py approve <id>
python3 integral.py deny <id>
python3 integral.py trace
python3 integral.py metrics
python3 integral.py compact
python3 integral.py lang "नमस्ते"
python3 integral.py tag "https://github.com/rezuca/scar invoice.pdf"
python3 integral.py backup state_backup.zip
python3 integral.py argon
python3 integral.py nema-rule
python3 integral.py dream
python3 integral.py tick --idle --charging
python3 integral.py mode balanced
python3 integral.py hud
python3 integral.py shield "check input safety"
python3 integral.py connect --write
python3 integral.py vault list
python3 integral.py identity
python3 integral.py init balanced
python3 integral.py titan-export
python3 integral.py verify
python3 integral_glyph.py --tui
python3 integral_server.py
./setup_termux_widgets.sh
```

## Architecture Map

- **Core & Bridge:** `integral_router.ti` (pure integer Titanium weights + `ti_integral_grade`), `integral_bridge.c` (strict C11 JSON emitter), `integral_adapter.py`.
- **Intake & Intelligence:** `integral_intake.py`, `integral_senses.py`, `integral_intel.py` (language detection, Thal auto-tagging, wake-word, `doctor`).
- **Policy & Security:** `integral_policy.py` (Titanium/Scar hook), `integral_security.py` (taint gate, signed approvals, rate limiter, redaction, audit log), `integral_confirm.py`, `integral_hardening.py`.
- **Memory & Ops:** `integral_memory.py` (dedup, TTL, recall, forget, pinning, rollup), `integral_micro_memory.py` (precision micro-fact store with update history & integer hybrid recall), `integral_self_improve.py` (bounded, reversible self-improvement tuner with immutable safety gates), `integral_loop.py` (Nema emitter + JSONL journal), `integral_compact.py`, `integral_backup.py`, `integral_metrics.py`, `integral_rules.py`, `integral_runtime.py`.
- **Interfaces & Ecosystem:** `integral.py`, `integral_server.py` (`/` + `/api/*` + `POST /webhook/<source>`), `integral_webhook.py` (HMAC-SHA256), `integral_mcp.py` (stdio JSON-RPC 2.0), `integral_extras.py` (Argon, Nema, Client HUD, LAN delta sync), `integral_console.html` (zero-CDN obsidian + crimson `Live / Sim` console).

- **Zero-Trust Shield & Vault:** `integral_shield.py` (scoped HMAC-SHA256 capabilities, injection/smuggling guard, PBKDF2 Encrypt-then-MAC sealed envelopes, auto-lockdown), `integral_vault.py` (encrypted local secret store).
- **Calculus, Dream & Identity:** `integral_calculus.py`, `integral_dream.py`, `integral_identity.py`.
- **Robotics & Swarm:** `integral_robotics.py`, `integral_robotics.h`, `integral_mcu_firmware.c`, `integral_mcu_node.c` (unified CAN + fusion + Kalman + E-stop C11 node), `integral_serial.py` (cross-platform UART/USB-OTG bridge), `integral_arm.py` + `integral_arm.h` (2-link arm trajectory guard), `integral_sim_ui.html` (interactive Canvas robotics visualizer), `integral_slam.py` (pure-integer 2D log-odds SLAM mapper), `integral_dwa.py` (pure-integer Dynamic Window local obstacle-avoidance planner), `integral_fuzz.py` (1,300-case deterministic fuzz & fault-injection suite), `integral_audit.py` (AST invariant & release-gate auditor), `integral_voice.py` (6-language offline E-stop/voice router), `DEPLOYMENT.md`, `CONTRIBUTING.md`, `integral_motion.py`, `integral_mneme_bridge.py`, `integral_swarm.py`, `integral_fusion.h` (freestanding C11 MCU fusion header), `integral_mission.py` (deterministic Behavior Tree + SafetyGuard), `integral_fleet.py` (pure-integer odometry + health monitor + SHA-256 black-box recorder), `integral_sim.py` (deterministic closed-loop robotics simulator), `integral_can.py` + `integral_can.h` (byte-identical Python/C11 13-byte CAN-style CRC-8 codec), `integral_sensor_fusion.py` (integer complementary + 1D Kalman + 8-sector obstacle map + kinematic velocity envelope), `integral_titan_export.py` (freestanding zero-libc C11 header), `integral_sync.py` (encrypted cross-device sync), `integral_pipeline.py` (declarative ceiling-gated organ pipelines).
- **Enterprise & Termux:** `integral_enterprise.py`, `integral_glyph.py` (34-col boxed Unicode TUI), `integral_scheduler.py`, `integral_termux.py`, `integral_connect.py`, `integral_nema.py` (HMAC-signed bridge to `127.0.0.1:7331`), `setup_termux_widgets.sh`.

Copy `.env.example` to `.env` to bind your local organ commands, Titanium/Scar paths, Nema bus, server token, and webhook secret.
