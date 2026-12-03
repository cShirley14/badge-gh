#!/usr/bin/env bash
# Screenshot key screens upright and flipped to check button hints are readable
# and match the controls. Requires serve.mjs and a visible browser tab.
set -euo pipefail
D="$(dirname "$0")/../drive.sh"
for side in false true; do
  tag=$([ "$side" = true ] && echo flipped || echo upright)
  $D rotate "$side"
  $D reload; $D wait 1500
  $D shot "$tag-1-attract"
  $D press left; $D wait 500            # attract -> timeline
  $D shot "$tag-2-timeline"
  $D press left; $D wait 400            # timeline -> actions menu
  $D shot "$tag-3-menu"
  $D press left; $D wait 400            # back to timeline
  $D press select; $D wait 500          # spinner
  $D shot "$tag-4-spinner"
done
$D rotate false
$D log
