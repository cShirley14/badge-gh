---
inclusion: fileMatch
fileMatchPattern: ["badge/apps/nixos_lifelog/**", "tools/nixos_lifelog/**"]
---

# NixOS Lifelog app notes

Updated 2026-12-02. Re-read the code before relying on line-level details.
Current task status lives in `.kiro/handoff.md` (local only, ephemeral).

## History you need to know

- The publish feature (Wi-Fi and USB-C) was written in an earlier Copilot session
  and existed ONLY on the badge, never in git. On 2026-12-02 it was pulled off the
  badge and merged into the working tree (uncommitted at time of writing).
  Original badge copy: `~/badge-backups/nixos_lifelog-20261202-142432/installed`.
- Before deploying anything, diff the badge's installed app against the repo
  (`badge-debug` skill). Never assume the repo is newer than the badge.
- The laptop-side `tools/nixos_lifelog/usb_bridge.py` that USB-C publish needs
  was lost. It is not in git or anywhere in `~`. USB-C publish cannot work until
  it is rewritten. Protocol: badge side is `usb_bridge.py` (lines prefixed
  `LIFELOG/1 ` + JSON with `id`, `action` `check`/`publish`; reply needs matching
  `id` and `ok: true`).

## Structure

- `lifelog.py`: pure model, unit-tested. Entry fields: `gen`, `parent`, `prefix`,
  `tag`, `hash` (FNV-1a), `root`, optional `id`. `MAX_GENERATIONS = 100`.
  Helpers `rollback_problem(state, gen)` and `gc_summary(state)` hold the
  rollback/GC rules the UI uses.
- `__init__.py`: UI state machine in `update()`. Modes: `attract`, `timeline`,
  `spinner`, `menu`, `confirm`, `code`, `qr`, `gesture`, `gc_ready`, and
  `sync_*` (publish flow, handled by `update_sync`/`draw_sync`).
  Menu: Roll back, Collect garbage, Nix flourish, Wi-Fi publish, USB-C publish.
- Publish modules: `github_sync.py` (OAuth device flow, GitHub App client ID
  `Iv23liZS0BMlo99F7Ma3`), `github_transport.py` (TLS sockets pinned to
  `github-root.der`, USERTrust ECC root, verified to chain for github.com and
  api.github.com on 2026-12-02), `github_publish.py` (PUT
  `published/lifelog.json`, which triggers `nix-public-build.yml`).
  The token lives in memory only; nothing is stored in `secrets.py`.
- State: `/state/nixos_lifelog.json`.

## Decisions made

- GC/rollback keep Nix semantics (like `nix-collect-garbage -d`): after GC only
  the current generation is a profile root; ancestors are kept but can't be
  rolled back to. The UI explains this (hollow dot, explicit refusal messages,
  menu shows rollback target, "NOTHING TO COLLECT" when nothing to do).
- Clock: after Wi-Fi joins, the app calls `ntptime.settime()` if the year < 2026,
  because the RTC boots at 2021 and TLS would fail. Uses `ntptime.timeout = 3`
  and up to `NTP_ATTEMPTS = 4` tries 1 s apart across frames (default 1 s timeout
  failed on hardware right after joining).
- Wi-Fi credentials: the firmware reads `/secrets.py` on internal flash, not
  `/system/secrets.py`. See `badge-debug` skill (`sync_root_secrets.py`).

## Root causes found (2026-12-02)

- Rollback "broken": cursor starts on the current gen, so rollback was a silent
  no-op; after GC, every older gen was un-rooted and refused without explanation.
- GC "broken": linear history removes 0 entries; the old toast said
  "COLLECTED 0 ENTRIES".
- Wi-Fi publish "broken": badge clock at 2021 makes `github_transport.request`
  refuse ("Badge clock is not set"). Also requires 2.4 GHz Wi-Fi.

## Still open / unverified

- Shake threshold `32000*32000` on raw `badge.imu()` (~1.95 G at 16384/G, per the
  skill's API reference). Select is the fallback. Not tested on hardware.
- Text fit of the new confirm-screen lines is not checked on a screen.
- GitHub App install/permissions on `cshirley14/badge-gh` not verified.

## Validation checklist for changes

1. Unit tests (commands in `badge-project` steering); 20 tests as of 2026-12-02.
2. `validate_app.py badge/apps/nixos_lifelog` from `hyb26-skill`.
3. Simulator for layout only (see `badge-project` steering).
4. Physical badge: both orientations, state persistence across reopen, GC
   confirm, rollback confirm, Wi-Fi publish. Say explicitly when step 4 was not done.

## Wi-Fi publish: verified on hardware (2026-12-02)

- End to end works: commit 7693fe0 by cShirley14 ("Publish approved badge encounters").
- Requires the user-owned GitHub App "NixOS Lifelog" (client ID Iv23liZS0BMlo99F7Ma3) to be
  INSTALLED on `cShirley14/badge-gh` with Contents: Read and write. Created and authorized
  but not installed gave HTTP 403 on the PUT after the access check passed.
  Check https://github.com/settings/installations.
- Each publish needs a fresh device sign-in code (token is kept in memory only, by design).
