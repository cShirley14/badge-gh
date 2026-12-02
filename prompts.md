#  MASTER GITHUB COPILOT SPECIFICATION (COPY-PASTE INTO COPILOT CHAT / CLI)
Build a MonaOS MicroPython app for the GitHub Badger 2350 (RP2350B, 320x240 color IPS display, 5 front buttons UP/DOWN/
A/B/C, 8 capacitive touch pads, accelerometer, 4-zone rear LEDs) called "NixOS Lifelog". Choose the cleanest idiomatic
MonaOS APIs for display, input, sensors, and persistence.
1. VISUAL DESIGN & SHOW-FLOOR ATTRACT MODE:
- Palette: Nix Dark (#0D1117), Nix Blue (#5277C3), Nix Cyan (#7EBAE4), Green (#3FB950), Orange (#F0883E).
- Idle Attract Mode (after 15s of no input): Render an animated, pulsing 6-arm NixOS snowflake/lambda emblem with
rotating cyan/blue rings, a live ticker of the latest committed generation ("LATEST: MET:SAR -> /nix/store/8f2a1c"),
breathing blue rear LEDs, and a blinking "PRESS ANY BUTTON TO SIGN MY NIX STORE" prompt. Any button or touch wakes to
the Timeline.
- Timeline Mode (Main View): Top NixOS bootloader header showing active GEN # and full FNV-1a/CRC32 /nix/store/
<hash>-irl path. Center stage draws a visual git-style commit graph of generations: active nodes in cyan along the main
branch; rolled-back nodes branched off in dimmed orange/gray with "(RB)".
2. INTERACTIVE CONTROLS & FLEXIBLE ARCADE TAG SPINNER:
- UP / DOWN: Scroll through generation history in Timeline Mode; cycle characters (A-Z, 0-9) in Spinner Mode.
- Button A: In Timeline, opens Arcade Tag Spinner. In Spinner, locks current character slot and advances to next
slot.
- Button C: In Spinner, cycles category prefix: MET: (person), ORG: (company), SES: (session code), SWG: (swag/
coffee). Default 3 character slots (up to 6 slots allowed for SES: codes like AIM304). In Timeline, toggles live /etc/
nixos/configuration.nix code split-screen view.
- Capacitive Octocat Touch Pad (8 pads) OR Hold A: Signs and commits the derivation once at least 2 characters are
entered (allowing fast 2-letter tags like "GH" or 3-6 letter tags). Triggers a flashy "nix-build --pure..." progress
sweep, cyan border flash, saves to generations.json, and sets the 4 rear LEDs to a deterministic color signature derived
from the hash.
- Button B: In Timeline, marks selected generation as rolled back ("Build failed - Rolling back"), plays a visual
glitch/rewind flash, and reverts rear LEDs to the previous active generation's signature. In Spinner/Code view, cancels
back to Timeline.
- Accelerometer Shake: Triggers "nix-collect-garbage -d" — animates rolled-back branch nodes shattering/falling off
screen with an orange incinerator LED sweep, purging rolled-back entries from generations.json.
3. REPO REPRESENTATION & DOCS:
- Also generate a host flake.nix + Python converter script that ingests generations.json from the badge's USB Mass
Storage drive and builds real reproducible /nix/store derivations for every logged encounter. Write README.md explaining
both Path A (MonaOS + host flake) and Path B (native Nix on Linux)

#  BEHAVIORAL PSEUDO-CODE BLUEPRINT (REFERENCE ARCHITECTURE FOR COPILOT)
STATE:
generations = load_json("generations.json") or [ {gen: 1, prefix: "ORG", tag: "GH", hash: fnv1a("GEN1:ORG:GH"),
status: "active"} ]
mode = TIMELINE | ATTRACT | SPINNER | NIX_CONFIG
spinner = { prefix: "MET"|"ORG"|"SES"|"SWG", chars: ["A","A","A"], slot: 0, min_len: 2, max_len: (6 if SES else 3) }
LOOP every frame:
if idle_time > 15s and mode == TIMELINE: mode = ATTRACT
read buttons (UP, DOWN, A, B, C), capacitive_pads[0..7], accel_magnitude
if mode == ATTRACT:
animate_pulsing_nix_snowflake() + breathe_rear_leds(nix_blue)
if any_input: mode = TIMELINE
elif mode == SPINNER:
if UP/DOWN: cycle spinner.chars[spinner.slot] through A-Z, 0-9
if C: cycle spinner.prefix (MET -> ORG -> SES -> SWG), reset chars
if A: advance spinner.slot (append slot up to max_len, or commit if at max_len)
if any(capacitive_pads) and len(spinner.chars) >= 2:
new_hash = fnv1a(next_gen + prefix + joined_chars)
append active generation to generations; save_json()
flash_screen("nix-build --pure -> " + new_hash) + set_4_rear_leds_from_hash(new_hash)
mode = TIMELINE
elif mode == TIMELINE:
if UP/DOWN: move cursor across generations
if A: open SPINNER
if B: mark selected generation status = "rolled_back"; save_json(); flash_rewind(); revert_leds_to_latest_active()
if C: toggle NIX_CONFIG view (renders live configuration.nix reflecting active generation)
if accel_magnitude > SHAKE_THRESHOLD:
animate_incinerator_shatter(); filter out rolled_back entries; save_json()

#  STEP-2 COPILOT PROMPT: HOST FLAKE & VISUAL REPO GENERATOR
Create the host-side Nix flake and visual GitHub showcase for my Badger 2350 NixOS Lifelog so every concept is 100%
technically accurate to real Nix:
1. Nix-Faithful flake.nix:
- Read generations.json via builtins.fromJSON (builtins.readFile ./generations.json).
- Synthesize a chain of real pkgs.writeTextFile derivations (gen-01, gen-02, ...) where each active generation
embeds a reference to the previous active generation's store path (prevGen), forming an authentic Nix dependency
DAG verifiable via nix-store -q --tree.
- Expose packages.default (the latest active profile closure), packages.badge-app (packaging the MonaOS __init__.py
and icon.png cleanly into /nix/store), and a devShells.default with Python 3.
2. Visual Repo Sync Script (sync_repo.py):
- Run nix build and nix path-info on each generation in generations.json to capture genuine /nix/store/<32-char-
base32>-* paths.
- Generate closure-card.svg (Nix-blue #5277C3 & cyan #7EBAE4) displaying the live active store path, total active
vs. unreferenced GC-root generations, and colored blocks matching each visitor's deterministic 4-zone LED RGB
signature.
- Auto-update a ```mermaid DAG block inside README.md showing profile symlinks (gen-01-link → store closure), the
active pointer, and rolled-back branches marked as unreferenced GC roots until nix-collect-garbage -d runs.