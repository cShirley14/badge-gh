---
inclusion: always
---

# GitHub Universe 2026 badge project

Repo: `cShirley14/badge-gh`. It holds one badge app, `badge/apps/nixos_lifelog`
("NixOS Lifelog"), plus host tooling and a GitHub Pages keepsake site.
Target hardware: GitHub Universe 2026 badge (RP2350B, MicroPython, 320x240 LCD).

## Where to look first

- Badge API, app contract, serial and deploy workflow: skill `hyb26-skill`
  (`.kiro/skills/hyb26-skill/`). Activate it before touching badge code,
  deploying, or talking to a connected badge.
- Tested commands for THIS machine (serial permissions, probes, disk mode,
  setting Wi-Fi without exposing the password): skill `badge-debug`.
- Current task status: `.kiro/handoff.md` if it exists. Read it first.
- The badge may hold code that is not in git. Diff it before any deploy.
- App design, state machine and known issues: `nixos-lifelog-app` steering.
- Upstream reference (not in this repo): https://github.com/badger/home,
  especially `badge/AGENTS.md` and `hardware/README.md`.
- Never use `badge25/` (Universe 2025) APIs.

## Source of truth order

1. The connected badge (read files and REPL output over USB serial).
2. `badger/home` docs and reference apps.
3. The browser simulator (https://badger.github.io/simulator, use Chromium;
   `/editor` redirects there). It is a convenience,
   not proof. It reports Wi-Fi as always connected and a still, upright IMU.

The Copilot "Badge Simulator canvas" extension does not run in Kiro. Use the
standalone host instead (verified working 2026-12-02, live reload on save):

- Start: `nohup nix shell nixpkgs#nodejs -c node tools/badge_simulator/serve.mjs nixos_lifelog --port 8765 > /tmp/badge-sim.log 2>&1 &`
- Open: `chromium --new-window http://127.0.0.1:8765/` (keep the tab visible; hidden tabs pause)
- Drive it: `curl -s -X POST -d '{"button":"select"}' http://127.0.0.1:8765/ctl/press`,
  `curl -s -o shot.png http://127.0.0.1:8765/ctl/screenshot`, `curl -s http://127.0.0.1:8765/ctl/log`
- The user may be clicking in the same window. Say before pressing buttons remotely.
- The page's **Deploy** button works (copy with backup, diff verify, unmount, reset or
  "press RESET once"). Progress: `curl -s http://127.0.0.1:8765/ctl/deploy` and
  /tmp/badge-sim.log. Pressing Deploy counts as the user's approval to deploy.

## Environment (NixOS)

- No global `python3` or `mpremote`. Use `nix shell nixpkgs#python3 -c python3 ...`.
  Do not use `nix-shell -p python3`: it fetches gcc/stdenv (~69 MiB) and stalls.
  For mpremote, try `nix shell nixpkgs#mpremote -c mpremote ...` and confirm it
  resolves before relying on it.
- Commands (verified passing 2026-12-02):
  - Validate: `timeout 150 nix shell nixpkgs#python3 -c python3 .kiro/skills/hyb26-skill/scripts/validate_app.py badge/apps/nixos_lifelog; echo "EXIT=$?"`
  - Tests: `timeout 150 nix shell nixpkgs#python3 -c python3 -m unittest discover -v -s badge/apps/nixos_lifelog -p 'test_*.py'; echo "EXIT=$?"`
    and the same with `-s tools/nixos_lifelog -p 'test_showcase.py'`.

## Running commands so failures are visible

- Run in the foreground with `timeout N` and print `EXIT=$?` (124 = timed out).
- Show full output. Do not pipe through `grep`, `tail`, or `head`, and do not add
  `sleep` waits. If output is too large, write it to a log file and read the file.
- Avoid `-v`/verbose Nix flags unless debugging Nix itself.

## Committed files stay machine-neutral

- Never write the local username, home paths, config repo paths, hostnames, IPs,
  device serials, SSIDs, or password lengths into committed files (skills,
  steering, READMEs, scripts). Use `$USER`, `<hotspot>`, or generic wording.
- Machine-specific notes go only in `.kiro/handoff.md`, which is excluded from git.
- Scan staged files for these before every commit, not just for tokens.

## Hard rules for a connected badge

- Run only one serial command at a time. Connecting can reset the running app.
- `/system` is read-only over serial. Deploy through USB Disk Mode with
  `deploy_app.py` (preview first, add `--write` only after the user approves).
- Never copy files to the `RP2350` drive (bootloader).
- Ask before any deploy, reset, or write to the badge. Reading is fine.
- Never commit a filled `secrets.py`, Wi-Fi credentials, or `GITHUB_TOKEN`.
- Encounter tags must not be published without the person's consent.

## Report honestly

State which checks ran: unit tests, static validation, simulator, physical badge.
Do not call something hardware-verified from static checks.
