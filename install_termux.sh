#!/usr/bin/env bash
# install_termux.sh — One-command Termux / Linux bootstrap for Integral (∫).
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export INTEGRAL_HOME="${INTEGRAL_HOME:-$HOME/.integral}"
mkdir -p "$INTEGRAL_HOME"

if command -v pkg >/dev/null 2>&1; then
  pkg install -y python clang make >/dev/null 2>&1 || true
fi

for tool in python3 make; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Missing required tool: $tool" >&2
    exit 1
  fi
done

cd "$REPO_DIR"
make manifest
make test
python3 integral.py showcase

echo "Integral (∫) ready. State dir: $INTEGRAL_HOME"
