# Contributing to Integral (`∫`)

Thanks for helping build **Integral Intelligence (`∫`)**. Please keep changes small, deterministic, and aligned with the core rules:

## Ground Rules
1. **Versionless by design**: Do not add version numbers to `Integral` branding, cover art, docs, or release headers.
2. **Pure integer math in core & robotics**: No floats, `/`, or `%` inside Titanium (`.ti`) policy files, C11 MCU headers, or robotics safety math.
3. **Zero external dependencies**: Strict C11 (`-std=c11 -Wall -Wextra -Wshadow -Wundef -Werror`), stdlib Python 3, and zero-CDN HTML/JS.
4. **Cross-platform & Termux-safe**: Never hardcode `/tmp` (use `TMPDIR` or `tempfile.gettempdir()`), and degrade gracefully when optional hardware/OS tools aren't present.
5. **Safety honesty**: Software E-stops and velocity clamps always supplement — never replace — physical hardware kill switches.

## Before Opening a PR
```sh
make manifest
make sanitize
make test
```

Every check must print `1`, all C11 binaries must pass **ASan + UBSan**, and `integral_can.py` / `integral_can.h` must remain byte-identical on the wire.
