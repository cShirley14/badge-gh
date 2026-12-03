---
name: badge-debug
description: Tested commands and probe scripts for debugging this repo's GitHub Universe 2026 badge on this NixOS machine. Use when connecting to the badge, reading its state or files, checking Wi-Fi, the clock, or secrets.py, switching to USB Disk Mode, or setting Wi-Fi credentials. Complements hyb26-skill with machine-specific, verified steps.
---

# Badge debugging (this machine)

All commands below were run successfully on 2026-12-02 unless marked otherwise.
Run one serial command at a time. Always use `timeout` and print `EXIT=$?`.

## Serial access

`/dev/ttyACM0` is `root:dialout 0660`.
- Permanent: add `dialout` to your user's `extraGroups` in your NixOS config
  then rebuild (`sudo nixos-rebuild switch`),
  then log out/in and restart Kiro.
- Temporary: the user runs `sudo setfacl -m u:$USER:rw /dev/ttyACM0`.
  Lost every time the badge re-enumerates (disk mode, eject, reset, power off).
- Check: `test -r /dev/ttyACM0 && test -w /dev/ttyACM0; echo EXIT=$?`

## Commands

```sh
M="nix shell nixpkgs#mpremote -c mpremote"            # mpremote 1.25.0
P="nix shell nixpkgs#python3 nixpkgs#mpremote -c python3 -B"
S=.kiro/skills/badge-debug/scripts
timeout 60 $M devs                                       # find port (2e8a:1101)
timeout 90 $P .kiro/skills/hyb26-skill/scripts/badge_serial.py info
timeout 60 $M connect /dev/ttyACM0 run $S/badge_probe.py # clock, secrets presence
timeout 45 $M connect /dev/ttyACM0 run $S/wifi_probe.py  # Wi-Fi join + NTP (20 s)
timeout 120 $M connect /dev/ttyACM0 fs cp :/state/nixos_lifelog.json /tmp/state.json
timeout 120 $M connect /dev/ttyACM0 fs cp -r :/system/apps/nixos_lifelog /tmp/installed
```

## USB Disk Mode and Wi-Fi credentials

1. `$M connect /dev/ttyACM0 exec "import powman; powman.reset_into_msc()"`
   An `OSError: [Errno 5]` traceback is expected: the badge reboots mid-command.
2. BADGER auto-mounts at `/run/media/$USER/BADGER` (BADGER root = `/system`).
3. Credentials: the USER runs `$S/set_wifi.sh` themselves. Never ask for the
   password in chat and never print `WIFI_PASSWORD`.
4. Eject: `$P .kiro/skills/hyb26-skill/scripts/badge_serial.py eject`, then
   restore serial access (setfacl) if the permanent fix isn't active.
5. On Linux, `eject` only runs `udisksctl unmount`; the badge never sees an
   eject and STAYS in disk mode (serial stays up, so the script's "Badge
   restarted" message is misleading). Upstream `hardware/USB_SERIAL.md` says to
   finish with a hard reboot: `$M connect /dev/ttyACM0 reset` (needs serial
   access), or the user presses RESET once (a double tap re-enters disk mode).
   Confirm with `lsblk -o NAME,LABEL`: no BADGER disk means it left disk mode.
6. `udisksctl unmount` then `udisksctl power-off -b /dev/sda` DOES end disk mode
   without serial access (2026-12-02), but power-off also detaches the USB port on
   the laptop side: the badge does not re-enumerate (no /dev/ttyACM0) until the
   user unplugs and replugs the cable. Use it only when the user can replug.

## Preferred deploy: the simulator's Deploy button

With `tools/badge_simulator/serve.mjs` running, the page's **Deploy** button (or
`curl -s -X POST http://127.0.0.1:8765/ctl/deploy`) does disk mode, copy with
backup, `diff -rq` verify, and unmount. Check progress:
`curl -s http://127.0.0.1:8765/ctl/deploy` (`state`: running/done/error, `steps`).
Verified working 2026-12-02 16:26. It resets the badge itself when it can reach
the serial port, falling back to `sg dialout -c ...` when Kiro started before the
user joined `dialout`. If `state` is `done` but says "Press RESET once", tell the
user immediately.

## Serial access without setfacl (2026-12-02)

`dialout` is now in the user's NixOS config and active (`getent group dialout`
lists your user). Until Kiro is restarted after a re-login, prefix serial
commands with `sg dialout -c "..."`, e.g.
`sg dialout -c "nix shell nixpkgs#mpremote -c mpremote connect /dev/ttyACM0 reset"`.
This survives every badge reconnect. setfacl is no longer needed.

## The USB-C publish bridge owns the serial port

If `tools/nixos_lifelog/install_bridge_service.sh` was run, a systemd user
service holds the badge's serial port whenever it is plugged in. Before any
`mpremote` command, pause it, and resume afterwards:

```sh
systemctl --user stop lifelog-bridge.path lifelog-bridge.service
# ... mpremote commands ...
systemctl --user start lifelog-bridge.path
```

The simulator's Deploy button does this automatically. Logs:
`journalctl --user -u lifelog-bridge.service -f`.

## After EVERY deploy (required)

The badge does not leave disk mode on its own from Linux. Neither `eject`
(unmount only) nor `udisksctl power-off` (badge screen still showed USB Disk
Mode on 2026-12-02) returned it to the menu. Finish one of these ways and say so
to the user immediately, not later:

1. If serial access works: `$M connect /dev/ttyACM0 reset` (upstream
   `hardware/USB_SERIAL.md`, "Finish with a hard reboot").
2. Otherwise tell the user: "Press RESET once (not twice). If the laptop no
   longer sees the badge, unplug and replug the cable."

Do not report a deploy as done until the user confirms the menu is showing.

## Known badge facts (2026-12-02)

- Firmware: MicroPython 1.29.0 preview, build `badger`; menu supports `icon.png`.
- RTC reads 2021-01-01 after boot. HTTPS on the badge needs `ntptime.settime()` first.
- `ntptime` (host `pool.ntp.org`), `wifi`, and `powman` modules exist on the badge.
- `/system/secrets.py` has `WIFI_SSID`, `WIFI_PASSWORD`; no `REGION` (only the
  clock app uses REGION, for daylight saving).
- macOS leftovers on the badge: `/system/._secrets.py`, `/system/apps/._nixos_lifelog`.
  Harmless; remove during a disk-mode session if the user agrees.
- Wi-Fi: use a 2.4 GHz network. iPhone hotspots: enable "Maximize Compatibility".
- Diagnose Wi-Fi with `wifi_scan.py` first (scan + raw status codes). The app's
  `wifi` module hides the reason and takes >15 s to report a failure.
- TWO secrets files. The firmware imports `/secrets.py` from internal flash (the
  `wifi` module and `apps/system` use it), NOT `/system/secrets.py`, which is the
  one visible on BADGER. Editing BADGER alone changes nothing. After editing
  `BADGER/secrets.py`, eject, then run `sync_root_secrets.py` (copies on-device,
  backs up to `/secrets.py.bak`). Check with `which_secrets.py` (prints lengths only).
- 2026-12-02: Wi-Fi had NEVER worked on this badge. Root cause: a stale
  password in `/secrets.py`. After syncing, the hotspot (2.4 GHz) joined
  in about 3 s. Radio country `XX`.
- NTP: `ntptime.settime()` with the default 1 s timeout failed (OSError 110) right
  after joining; with `ntptime.timeout = 3` it succeeded in 98 ms (`ntp_probe.py`).
