#!/usr/bin/env bash
# setup_termux_widgets.sh — Install one-tap Android home-screen shortcuts for Integral (∫).
set -euo pipefail

INTEGRAL_DIR="$(cd "$(dirname "$0")" && pwd)"
SHORTCUTS_DIR="${HOME}/.shortcuts"
mkdir -p "${SHORTCUTS_DIR}"

write_shortcut() {
  local name="$1"
  local body="$2"
  local target="${SHORTCUTS_DIR}/${name}"
  cat > "${target}" <<EOF
#!/usr/bin/env bash
cd "${INTEGRAL_DIR}" || exit 1
${body}
echo ""
read -r -p "Press Enter to close..." _
EOF
  chmod +x "${target}"
}

write_shortcut "integral_hud.sh"   'python3 integral.py hud'
write_shortcut "integral_tick.sh"  'python3 integral.py tick --idle --charging'
write_shortcut "integral_dream.sh" 'python3 integral.py dream'
write_shortcut "integral_held.sh"  'python3 integral.py held'

echo "Installed Integral shortcuts into ${SHORTCUTS_DIR}:"
ls -1 "${SHORTCUTS_DIR}"/integral_*.sh
