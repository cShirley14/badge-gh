#!/usr/bin/env bash
# Reproduce the user's case in the simulator: 3 linear Person encounters, collect
# garbage, then delete the current generation (expect GEN 03 gone, 01-02 kept).
# Requires serve.mjs running and a visible browser tab. Shots go to $SHOTS.
set -euo pipefail
D="$(dirname "$0")/../drive.sh"
add_person() {            # from attract or timeline: open spinner, make 2 initials, save
  $D press select; $D wait 500
  $D press up               # first letter A -> B
  $D press select           # tap: next letter
  $D press select 1100      # hold: save -> QR screen
  $D wait 700
  $D press left; $D wait 500  # QR -> timeline
}
$D rotate false
$D reload; $D wait 1500
$D shot 00-start
add_person; add_person; add_person
$D shot 01-three-gens
$D press left; $D wait 400                  # timeline -> actions menu
$D press down; $D press select; $D wait 400  # Collect garbage -> gc_ready
$D press select; $D wait 400                 # preview -> confirm
$D shot 02-gc-confirm
$D press select; $D wait 600                 # confirm GC -> timeline
$D shot 03-after-gc
$D press left; $D wait 400
$D press down; $D press select; $D wait 400  # Collect garbage again
$D shot 04-nothing-to-collect
$D wait 1700
$D press left; $D wait 400
$D press down; $D press down; $D wait 300    # Delete current
$D shot 05-menu-delete
$D press select; $D wait 400
$D shot 06-delete-confirm
$D press select; $D wait 600
$D shot 07-after-delete
$D log
