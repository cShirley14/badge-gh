# NixOS Lifelog

NixOS Lifelog turns encounters into a simulated Nix profile timeline.

## Usage

The attract screen offers Timeline, QR, and Add on the three bottom buttons.
In the timeline, on-screen labels identify the bottom buttons: Left opens
actions, Right cycles through views, and Select adds an encounter. The side Up
and Down buttons browse generations. The views include an illustrative
configuration and a QR code.
Saving an encounter opens its QR keepsake immediately. The link contains its
generation number, tag, and encounter ID; anyone with the link can see them.
The phone needs internet access to open the keepsake, but the badge does not
need Wi-Fi to create the QR. The QR option on the start screen shows the
current generation's keepsake, or the project link if there is no generation.
Scanning a QR never publishes an encounter.

In the tag spinner, choose Person (`MET`), Organization (`ORG`), Session (`SES`),
or Swag / Coffee (`SWG`). Up and Down change a character, Right changes category,
tapping Next moves to the next character, and holding Next saves.
Person takes exactly two initials. SES supports up to six characters; ORG and
SWG support up to three. Older three-letter Person entries still load.
Changing categories preserves each category's unfinished entry. Left cancels.
The Back touch pad returns to the Lifelog start screen from any screen,
discarding an unfinished entry; Home returns to the badge menu.

### Handing the badge over

Turn the badge upside down to hand it to someone: the screen flips and the
buttons stay intuitive for the new holder. Upright, the hints point at the
side buttons and the three front buttons. Flipped, the touch pad sits below the
screen, so the hints show its shapes instead: the D-pad changes letters
(up/down) and acts as Back and Category (left/right), and the circle is Next
(tap for the next letter, hold to save).

### Rollback, garbage collection, and delete

The actions menu offers rollback, garbage collection, delete current, the
optional Nix flourish gesture, and publishing. Each change shows a
confirmation screen first.

- **Roll back** switches to the generation highlighted in the timeline, so
  browse to it with Up and Down first; the menu shows the target, and it
  explains when a rollback isn't possible.
- **Collect garbage** removes other profile roots, then entries unreachable
  from the current generation. Kept ancestors then show a hollow dot: they are
  no longer profile roots and can't be rolled back to, as with
  `nix-collect-garbage -d`. Enter the screen first, then shake or press Select
  to preview; a shake never deletes anything on its own. It never deletes the
  current generation.
- **Delete GEN xx (current)** removes a mistaken entry: it deletes the current
  generation and makes its parent current again, keeping everything before it.
  Repeat it to step back further. It is refused when newer entries branch from
  the current generation.

Generation IDs, configuration, and garbage collection on the badge are
simulations, not Nix store operations; the real Nix builds happen on GitHub
after publishing. State is saved under `/state`, not on the USB mass-storage
volume. The rear case lights are white; their brightness patterns represent
each tag.

## Publishing

Publishing replaces the public timeline in
[`published/lifelog.json`](../../../published/lifelog.json). The repository's
workflow then builds each generation with Nix and deploys the
[generation graph](https://cshirley14.github.io/badge-gh/preview/). Tags,
encounter IDs, and the timeline become public, so publish only with each
person's consent. Nothing is uploaded until you review every encounter on the
badge and hold Confirm; Back cancels. A conflicting update fails rather than
overwriting.

### Wi-Fi publish (recommended)

1. Set `WIFI_SSID` and `WIFI_PASSWORD` for a **2.4 GHz** network. A phone
   hotspot works; on an iPhone, turn on Maximize Compatibility.
   The firmware reads `/secrets.py` from internal storage, not the
   `secrets.py` visible on the BADGER drive, so after editing the BADGER copy,
   copy it to `/secrets.py` over USB serial (see `.kiro/skills/badge-debug`,
   `sync_root_secrets.py`).
2. The **NixOS Lifelog** GitHub App must be **installed** on
   `cShirley14/badge-gh` with Contents: Read and write. An App that is only
   created or authorized gets HTTP 403 on upload.
3. Choose **Wi-Fi publish**, open `github.com/login/device` on your phone, and
   enter the code shown on the badge. The token stays in memory only, so each
   publish asks for a fresh code.

After Wi-Fi connects, the app sets the clock with NTP (`pool.ntp.org`), because
the badge's clock starts in 2021 after every boot and TLS needs the real date.
The app trusts the USERTrust ECC root certificate (`github-root.der`, SHA-256
`4ff460d54b9c86dabfbcfc5712e0400d2bed3fbc4d4fbdaa86e06adcd2a9ad7a`, valid
until 2038); a GitHub certificate change may require updating it.

### USB-C publish

On a computer with `python3` and `git` access to this repository over SSH, run
`python3 tools/nixos_lifelog/usb_bridge.py` from the repository root while the
badge is plugged in, then choose **USB-C publish** on the badge. The bridge
commits as your git identity and pushes only after you hold Confirm on the
badge. Connecting a cable alone never uploads anything. The bridge owns the
serial port while it runs.

## Credits

The NixOS logomark on the web pages and the badge's snowflake are from the
[NixOS logo](https://github.com/NixOS/nixos-artwork/tree/master/logo),
originally designed by Simon Frankau and revised by Tim Cuthbertson, under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The badge version
uses flat colors and animates the shape. This project is not affiliated with or
endorsed by the NixOS project.

## Validation checklist

Verified on a Universe 2026 badge on 2026-12-02 unless noted.

- [x] Create two-initial Person tags and six-character Session codes.
- [x] Roll back, collect garbage, and see clear messages when nothing can be
  collected or rolled back.
- [x] Delete the current generation and keep its ancestors.
- [x] Flip the badge: screen, buttons, and touch-pad hints follow the holder.
- [x] Join a 2.4 GHz hotspot, set the clock with NTP, and publish over Wi-Fi
  through the device sign-in; the Nix build and website deploy succeed.
- [x] Return Home and reopen; the timeline persists.
- [ ] Publish over USB-C with the rewritten laptop bridge.
- [ ] Scan a generation QR code on a phone and verify its keepsake and the
  LinkedIn share flow.
- [ ] Verify LEDs, shake false positives, gesture calibration, and battery
  behavior.
