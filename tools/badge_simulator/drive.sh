#!/usr/bin/env bash
# Drive the running simulator (serve.mjs) from the shell.
#   drive.sh press select [ms]   drive.sh rotate true|false   drive.sh shot NAME
#   drive.sh reload              drive.sh log                 drive.sh wait MS
# Screenshots go to ${SHOTS:-/tmp/sim-shots}/NAME.png
set -euo pipefail
URL=${SIM_URL:-http://127.0.0.1:8765}
SHOTS=${SHOTS:-/tmp/sim-shots}
case "$1" in
  press)  curl -sf -X POST -d "{\"button\":\"$2\",\"ms\":${3:-120}}" "$URL/ctl/press" >/dev/null; sleep 0.4 ;;
  rotate) curl -sf -X POST -d "{\"upside_down\":$2}" "$URL/ctl/rotate" >/dev/null; sleep 0.8 ;;
  shot)   mkdir -p "$SHOTS"; curl -sf -o "$SHOTS/$2.png" "$URL/ctl/screenshot"; echo "$SHOTS/$2.png" ;;
  reload) curl -sf -X POST "$URL/ctl/reload" >/dev/null; sleep 2 ;;
  log)    curl -sf "$URL/ctl/log"; echo ;;
  wait)   sleep "$(awk "BEGIN{print $2/1000}")" ;;
  *) echo "unknown command $1" >&2; exit 2 ;;
esac
