#!/usr/bin/env sh
# setup_termux.sh — One-command setup & verification for Integral Intelligence (∫)
set -eu

echo "Checking tools..."
for tool in cc python3; do
  if command -v "$tool" >/dev/null 2>&1; then
    echo "  [ok] $tool -> $(command -v "$tool")"
  else
    echo "  [missing] $tool (install via: pkg install clang python)"
    exit 1
  fi
done

for opt in titanium_bin tesseract termux-speech-to-text whisper; do
  if command -v "$opt" >/dev/null 2>&1; then
    echo "  [ok] $opt -> $(command -v "$opt")"
  else
    echo "  [optional] $opt not found"
  fi
done

echo "Building and verifying..."
make test

if [ ! -f .env ] && [ -f .env.example ]; then
  cp .env.example .env
  echo "Created .env from .env.example — fill in your local organ paths."
fi

echo "Done. Run: python3 integral.py status"
