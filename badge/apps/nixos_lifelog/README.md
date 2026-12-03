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
The immediate keepsake is simulated; scanning does not publish an encounter.

In the tag spinner, choose Person (`MET`), Organization (`ORG`), Session (`SES`),
or Swag / Coffee (`SWG`). Up and Down change a character, Right changes category,
Select advances, and holding Select saves a tag of at least two characters.
Person takes exactly two initials. SES supports up to six characters; ORG and
SWG support up to three. Older three-letter Person entries still load. The
screen and buttons flip when the badge is turned upside down to hand it over.
Changing categories preserves each category's unfinished entry. Left cancels.
The Back touch pad returns to the Lifelog start screen from any screen,
discarding an unfinished entry; Home returns to the badge menu.

The actions menu offers rollback, simulated garbage collection, and the
optional Nix flourish gesture. Rollback switches the current profile root.
Garbage collection first removes other profile roots and then removes entries
unreachable from the current generation. Both show a confirmation screen.
Rollback targets the generation highlighted in the timeline, so browse to it
with Up and Down first; the menu shows the target. After collection, kept
ancestors appear with a hollow dot: they are no longer profile roots and can't
be rolled back to, as with `nix-collect-garbage -d`.
To remove a mistaken entry, use **Delete GEN xx (current)**. It deletes the
current generation and makes its parent current again, keeping everything
before it. Repeat it to step back further. It is refused when newer entries
branch from the current generation. Garbage collection never deletes the
current generation.
Enter the garbage collection screen first, then shake or press Select to
preview collection. A shake never deletes anything on its own and is ignored
outside that screen.

Generation IDs, builds, configuration, and garbage collection on the badge are
simulations, not actual Nix store operations. State is saved under `/state`, not
necessarily on the USB mass-storage volume. The rear case lights are white;
their brightness patterns represent each tag.

## Publishing

The experimental **Wi-Fi publish** action connects to configured Wi-Fi and
shows a device sign-in code. The GitHub App must be installed with access to
`cshirley14/badge-gh` and permission to update repository contents. Review all
encounters on the badge, then hold Confirm to replace the public timeline.
Tags, encounter IDs, and the timeline will be public. Back cancels; no upload
occurs without confirmation. The token is kept in memory only. A successful
upload triggers the repository's Nix build and website deployment; the badge
does not run Nix itself. Conflicting repository updates fail rather than being
silently overwritten.

For **USB-C publish**, connect the badge to a computer with `mpremote` and
the GitHub CLI installed and signed in. Start
`python3 tools/nixos_lifelog/usb_bridge.py` on the computer once. Select
**USB-C publish** on the badge and review the entries there. The bridge sends
them through the computer only after you hold Confirm. Connecting a cable
alone never uploads anything. The bridge owns the serial port while running.

The badge clock must be set correctly for TLS certificate validation. After
Wi-Fi connects, the app sets the clock with NTP (`pool.ntp.org`) if it reads a
year before 2026, as it does after every boot. The app
uses the USERTrust ECC root certificate (`github-root.der`, SHA-256
`4ff460d54b9c86dabfbcfc5712e0400d2bed3fbc4d4fbdaa86e06adcd2a9ad7a`);
GitHub certificate changes may require updating it. End-to-end publishing has
not yet been verified on hardware.

The snowflake is adapted from the [NixOS logo](https://github.com/NixOS/nixos-artwork/tree/master/logo),
originally designed by Simon Frankau and revised by Tim Cuthbertson, under
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The adaptation
uses flat colors and animates the shape.

## Validation checklist

- [x] Create two- and six-character tags in the simulator; check three-character
  tags and character cycling on hardware.
- [x] Roll back, create a new branch, preview and cancel GC, then confirm GC in
  the simulator.
- [x] Return Home and reopen; confirm the timeline survives a simulator restart.
- [ ] Scan a generation QR code on a phone and verify its keepsake.
- [x] Check the attract animation and both orientations in the simulator.
- [ ] On real hardware, verify LEDs, both orientations, shake false positives,
  gesture calibration, battery behavior and state persistence.
- [ ] Implement and verify phone-assisted Wi-Fi publishing, actual Nix builds,
  the generated keepsake page, and the LinkedIn share flow.
