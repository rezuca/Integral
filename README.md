&lt;p align=&quot;center&quot;&gt;&lt;img src=&quot;assets/integral_banner.svg&quot; alt=&quot;Integral&quot; width=&quot;100%&quot;&gt;&lt;/p&gt;

# Integral (`∫`)

> Integrate what is needed. Carve away what is not.

Pure-integer planning, memory, self-evolution, bounded sub-bot swarms, and freestanding zero-`malloc` C11 robotics. Built strictly versionless with zero external Python dependencies.

- **Integral (`∫`)** wakes only the specialist organs a moment needs (*Zeux*, *Mneme*, *Cruor*, *Eikon*, *Kinesis*, *Kerykon*) under a hard concurrency budget.
- **Scar (`−`)** sets boundary conditions on every external action (`allow` / `confirm` / `deny`).

## Quick Start

```sh
git clone https://github.com/rezuca/Integral.git
cd Integral
./install_termux.sh
```

Or run the checks manually:

```sh
make test
make sanitize
python3 integral.py preflight
```

## Verified Status

| Check | Result |
| :--- | :--- |
| Tracked files (`MANIFEST.sha256`) | **120** (`0` mismatches) |
| Test suite (`make test`) | **exit `0`** (`79` checks) |
| C11 sanitizers (`make sanitize`) | **13 / 13** ASan + UBSan clean |
| Audit (`integral_audit.py`) | **0** issues |
| Routing benchmark (`integral_bench.c`) | **0.47 ns / plan** |
| Red-team (`integral_adversary.py`) | **1000 / 1000** on starter skills |

## Stack

- **Policy & Shield** — `integral_router.ti` (pure-integer Titanium, zero `/`, `%`, `float`), `integral_bridge.c`, `integral_shield.py`, `integral_vault.py`, `integral_audit.py`.
- **Memory & RSI** — `integral_micro_memory.py`, `integral_grow.py`, `integral_rsi.py`, `integral_propose.py`, `integral_adversary.py`, `integral_pulse.py`, `integral_genome.py`.
- **Sub-Bot Swarm** — `integral_subbot.py` (`MAX_SUBBOTS=8`, `MAX_DEPTH=1`, `estop-all`), `integral_subbot_bus.py` (HMAC-signed, TTL-expiring), `integral_swarm_mission.py`.
- **C11 Robotics** — `integral_quadrature.h`, `integral_pid.h`, `integral_watchdog.h`, `integral_actuator.h`, `integral_diffdrive.h`, `integral_rover_node.c`, `integral_rover_esp32.ino`, `integral_can.h`.
- **Ecosystem & Daemon** — `integral_connect.py`, `integral_nema.py`, `integral_eco_hook.py`, `integral_daemon.py` (`127.0.0.1:7341`), `integral_mneme_bridge.py`.

## Common Commands

```sh
python3 integral.py status
python3 integral.py run "<task>"
python3 integral.py preflight
python3 integral.py showcase
python3 integral.py grow seed
python3 integral.py redteam energy_estimator
python3 integral.py rsi energy_estimator --gens 3
python3 integral.py pulse --gens 1
python3 integral.py pulse-verify
python3 integral.py genome export genome.json
python3 integral.py swarm-demo
python3 integral.py eco-pulse --gens 1
python3 integral.py daemon
```

## Environment Variables

| Variable | Purpose | Default |
| :--- | :--- | :--- |
| `INTEGRAL_HOME` | Persistent state directory | `$TMPDIR/integral_state` |
| `INTEGRAL_NEMA_URL` | Signed Nema event endpoint | `http://127.0.0.1:7331/event` |
| `INTEGRAL_NEMA_SECRET` | HMAC secret for Nema & daemon triggers | `integral-local` |
| `INTEGRAL_LLM_ENDPOINT` | OpenAI-compatible URL for `propose` | unset |
| `MNEME_LIB_PATH` | Path to native `libmneme.so` | auto-probe |

## Safety

- Self-evolution and sub-bots never modify `integral_rsi.py`, `integral_grow.py`, `integral_shield.py`, `integral_policy.py`, or safety gates (`scar_decision`, `estop`, `stop_mm`, `shield_enabled`).
- Candidate skills run in isolated `python3 -I` subprocesses with strict AST allowlists and mandatory red-team gating. Pair with **Argon** for untrusted code.
- Software watchdogs and E-stops supplement — never replace — physical kill switches, fuses, and BMS protection.

## Ecosystem

**Scar** (`−`) · **Mneme** · **Nema** · **Kerykon** · **Zeux** · **Cruor** · **Eikon** · **Kinesis** · **Thal** · **Argon** · **Titan OS**

Full technical docs: [ARCHITECTURE.md](https://www.google.com/search?q=ARCHITECTURE.md) · [`WHITEPAPER.md`](WHITEPAPER.md) · [GITHUB\_RELEASE.md](https://www.google.com/search?q=GITHUB_RELEASE.md)

## Connect

- **GitHub** — [github.com/rezuca](https://www.google.com/search?q=https%3A%2F%2Fgithub.com%2Frezuca)
- **Instagram** — [@rezuca](https://www.google.com/search?q=https%3A%2F%2Fwww.instagram.com%2Frezuca)
- **YouTube** — [@rezuca](https://www.google.com/search?q=https%3A%2F%2Fwww.youtube.com%2F%40rezuca)
- **Hugging Face** — [huggingface.co/rishadalam](https://www.google.com/search?q=https%3A%2F%2Fhuggingface.co%2Frishadalam)

## License

MIT — Copyright (c) 2026 Rishad Alam (`rezuca`).
