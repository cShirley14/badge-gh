#!/usr/bin/env zsh
# Set WIFI_SSID / WIFI_PASSWORD in BADGER/secrets.py. Run by the USER in their own
# terminal (password is read silently; never paste it into an agent chat).
# Prereq: badge in USB Disk Mode and BADGER mounted.
set -eu
B=$(findmnt -rn -o TARGET -S LABEL=BADGER || true)
if [[ -z "$B" ]]; then echo "BADGER not mounted. Try: udisksctl mount -b /dev/disk/by-label/BADGER" >&2; exit 1; fi
read -r "SSID?Wi-Fi name (2.4 GHz): "
read -rs "PASS?Password: "; echo
SSID="$SSID" PASS="$PASS" F="$B/secrets.py" nix shell nixpkgs#python3 -c python3 - <<'EOF'
import os, re
f = os.environ["F"]; s = open(f).read()
for k, v in (("WIFI_SSID", os.environ["SSID"]), ("WIFI_PASSWORD", os.environ["PASS"])):
    s, n = re.subn(r"^%s\s*=.*$" % k, lambda m: "%s = %r" % (k, v), s, flags=re.M)
    if n != 1: raise SystemExit("could not find " + k)
open(f, "w").write(s); print("updated", f)
EOF
unset PASS
