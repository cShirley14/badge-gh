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
The keepsake is simulated; actual Nix builds and GitHub sync are not connected
yet, and scanning does not publish an encounter.

In the tag spinner, choose Person (`MET`), Organization (`ORG`), Session (`SES`),
or Swag / Coffee (`SWG`). Up and Down change a character, Right changes category,
Select advances, and holding Select saves a tag of at least two characters.
SES supports up to six characters; other categories support up to three.
Changing categories preserves each category's unfinished entry. Left cancels.
The Back touch pad returns to the Lifelog start screen from any screen,
discarding an unfinished entry; Home returns to the badge menu.

The actions menu offers rollback, simulated garbage collection, and the
optional Nix flourish gesture. Rollback switches the current profile root.
Garbage collection first removes other profile roots and then removes entries
unreachable from the current generation. Both show a confirmation screen.
Enter the garbage collection screen first, then shake or press Select to
preview collection. A shake never deletes anything on its own and is ignored
outside that screen.

Generation IDs, builds, configuration, and garbage collection are simulations,
not actual Nix store operations. State is saved under `/state`, not necessarily
on the USB mass-storage volume. No Wi-Fi or public publishing is implemented.
The rear case lights are white; their brightness patterns represent each tag.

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
