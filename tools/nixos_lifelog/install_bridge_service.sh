#!/usr/bin/env bash
# Run the USB-C publish bridge automatically whenever the badge is plugged in.
#
#   tools/nixos_lifelog/install_bridge_service.sh            # install and enable
#   tools/nixos_lifelog/install_bridge_service.sh --remove   # stop and uninstall
#
# Installs two systemd *user* units (no root, no NixOS rebuild):
#   lifelog-bridge.path     starts the bridge when the badge's serial port appears
#   lifelog-bridge.service  runs tools/nixos_lifelog/usb_bridge.py; it exits when
#                           the badge is unplugged and starts again on replug
# Needs: your user in the `dialout` group, git over SSH to this repository
# without a passphrase prompt, and `nix` (for python3). Nothing is pushed unless
# someone holds Confirm on the badge.
# Debugging or deploying needs the serial port, so pause it first:
#   systemctl --user stop lifelog-bridge.path lifelog-bridge.service
# and resume with: systemctl --user start lifelog-bridge.path
set -euo pipefail
UNITS="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"
if [ "${1:-}" = "--remove" ]; then
  systemctl --user disable --now lifelog-bridge.path 2>/dev/null || true
  systemctl --user stop lifelog-bridge.service 2>/dev/null || true
  rm -f "$UNITS/lifelog-bridge.path" "$UNITS/lifelog-bridge.service"
  systemctl --user daemon-reload
  echo "Removed the Lifelog bridge service."
  exit 0
fi
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
NIX="$(command -v nix)"
mkdir -p "$UNITS"
cat > "$UNITS/lifelog-bridge.service" <<EOF
[Unit]
Description=NixOS Lifelog USB-C publish bridge
StartLimitIntervalSec=120
StartLimitBurst=5

[Service]
WorkingDirectory=$REPO
Environment=PATH=$PATH
ExecStart=$NIX shell nixpkgs#python3 -c python3 -u tools/nixos_lifelog/usb_bridge.py --port auto
Restart=on-failure
RestartSec=5
EOF
cat > "$UNITS/lifelog-bridge.path" <<'EOF'
[Unit]
Description=Start the NixOS Lifelog bridge when the badge is plugged in

[Path]
PathExistsGlob=/dev/serial/by-id/usb-Pimoroni_GitHub_Badger_2350*
Unit=lifelog-bridge.service

[Install]
WantedBy=default.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now lifelog-bridge.path
echo "Installed. Status: systemctl --user status lifelog-bridge.service"
echo "Logs:   journalctl --user -u lifelog-bridge.service -f"
