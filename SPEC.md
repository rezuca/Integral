# Integral (`∫`) — Timeless Specification

This document describes **Integral** independently of any programming language,
operating system, network, or vendor. Any engineer with a basic compiler — or
paper and pencil — can reproduce the system exactly from this page.

## 1. Axiom

Every input event is evaluated across a fixed set of organs:

- `mneme`   (memory recall and trace)
- `kerykon` (external action on the world)
- `zeux`    (reasoning and synthesis)
- `cruor`   (spoken output)
- `eikon`   (visual output)

All math uses **non-negative integers only**. Floating-point arithmetic,
division, and modulo are excluded from the core decision path so results are
bit-identical on every architecture.

## 2. Weight Scale

Each organ receives an integer weight in `{0, 250, 500, 750, 1000}`:

- `0`    — sleep / offline / denied
- `250`  — residual echo or heavy pressure slice
- `500`  — held awaiting explicit human confirmation (or moderate pressure)
- `750`  — mild pressure slice
- `1000` — run

## 3. Core Decision Rules

1. **Availability:** If an organ is unavailable (`0`), its weight is `0`.
2. **Boundary (`Scar`, `−`):** For `kerykon`, apply the subtractive decision
   *before* execution:
   - `deny`    (`0`) -> `0`
   - `confirm` (`2`) -> `500` (must be explicitly approved once; no replay)
   - `allow`   (`1`) -> `1000`
3. **Budget:** Heavy organs (`zeux`, `cruor`, `eikon`) consume one concurrency
   slot each from `max_active`. Once `max_active - active <= 0`, remaining
   heavy organs receive `0`.
4. **Pressure Grade:** Subtract `250` per pressure level (`0..3`); level `4+`
   forces `0`. Clamp below at `0`.
5. **Taint:** External/untrusted input may never auto-allow `kerykon`; upgrade
   `allow` to `confirm` whenever taint is untrusted.
6. **Asymptote:** Total integrated energy stays strictly `<= ceiling`
   (`5000` for 5 organs at `1000`).

## 4. Storage Invariant

- Append-only UTF-8 JSON Lines (`.jsonl`), one self-contained record per line.
- Atomic state updates write to `<file>.tmp` then rename into place.
- Every file in the archive is covered by a SHA-256 digest in `MANIFEST.sha256`.

## 5. Oath

> Integrate what is needed. Carve away what is not.
