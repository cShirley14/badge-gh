"""An offline, Nix-inspired encounter timeline."""

import os
import sys
import math
import random
import hashlib
import binascii
import machine

APP_DIR = "/system/apps/nixos_lifelog"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

from badgeware import State
import lifelog

badge.mode(HIRES | VSYNC)
# Flip the screen and logical buttons when the badge is handed over upside down.
# Another app may have left autorotate off; restore its value on exit
# (same pattern as badger/home apps/mona_paint).
previous_autorotate = badge.autorotate()
badge.autorotate(True)
screen.antialias = image.X2
screen.fill_rule = image.EVEN_ODD
screen.font = font.nope
body_font = font.load("/system/assets/fonts/MonaSans-Medium.af")

BG = color.rgb(18, 30, 43)
PANEL = color.rgb(32, 54, 72)
BLUE = color.rgb(82, 119, 195)
CYAN = color.rgb(126, 186, 228)
WHITE = color.rgb(233, 241, 250)
MUTED = color.rgb(171, 190, 208)
GREEN = color.rgb(63, 185, 80)
ORANGE = color.rgb(240, 136, 62)
GLOW = color.rgb(22, 38, 55)
GLOW_INNER = color.rgb(26, 44, 62)
PAD_OFF = color.rgb(62, 80, 98)  # unlit D-pad arms; dark so lit arms stand out
URL = "https://github.com/cShirley14/badge-gh"
IDLE_MS = 15000
HOLD_MS = 800

screen.font = body_font
side_labels = []
for label in ("UP", "DOWN"):
    width, _ = screen.measure_text(label, font_size=14)
    label_image = image(int(width) + 3, 17)
    label_image.pen = BG
    label_image.clear()
    label_image.font = body_font
    label_image.pen = WHITE
    label_image.text(label, 1, 1, 14)
    side_labels.append(label_image)
screen.font = font.nope

state = lifelog.initial_state()
try:
    State.load("nixos_lifelog", state)
    lifelog.validate(state)
except (ValueError, TypeError, KeyError) as exc:
    print("Lifelog state error:", exc)
    state = lifelog.initial_state()
    state_error = True
else:
    state_error = False

mode = "attract"
last_input = badge.ticks
cursor = max(0, len(state["generations"]) - 1)
page = 0
menu_index = 0
ATTENTION_EVERY_MS = 20000  # idle screen bursts into colour this often
ATTENTION_MS = 4000
# Battery saver: after this long with no button press, the rear lights turn off
# and the screen dims, except during the colour burst. Any press restores both.
IDLE_DIM_MS = 120000
DIM_PERCENT = 30
try:
    import badgeware as _bw
    FULL_BACKLIGHT = _bw.get_backlight()  # the user's saved setting
except (ImportError, AttributeError):
    _bw = None
    FULL_BACKLIGHT = None
backlight_now = FULL_BACKLIGHT
menu_items = ("Roll back", "Collect garbage", "Delete current", "Nix flourish",
              "Wi-Fi publish", "USB-C publish", "Sleep (turn off)")
prefix_index = 0
chars = ["A"]
slot = 0
drafts = [(["A"], 0) for _ in lifelog.PREFIXES]
select_started = None
confirm_action = None
flash_until = 0
flash_message = ""
flash_kind = "notice"
light_limit = 0.45
battery_checked_at = -30000
battery_pct = None
battery_charging = False
qr = None
qr_url = None
gesture_step = 0
gesture_baseline = 0
gesture_started = 0
shake_cooldown = 0
saved_lights = badge.caselights()
sync_auth = None
sync_wifi = None
sync_prepared = None
sync_page = 0
sync_error = ""
sync_waiting = False
sync_started = 0
sync_wifi_failure = 0
sync_method = "wifi"
sync_bridge = None
sync_ntp_tries = 0
sync_ntp_next = 0
NTP_ATTEMPTS = 4

# Adapted from the CC-BY NixOS snowflake; see README for attribution.
arm_points = (
    (-97.8, 5.4), (24.4, 217.1), (-31.7, 217.6), (-64.3, 160.7),
    (-97.2, 217.3), (-125.1, 217.3), (-139.4, 192.6),
    (-92.6, 112.1), (-125.8, 54.3),
)
arms = []
for index in (1, -1, 3, 0, 2, -2):
    a = index * math.pi / 3
    c, s = math.cos(a), math.sin(a)
    points = [vec2(x * c - y * s, x * s + y * c) for x, y in arm_points]
    arms.append((shape.custom(points), CYAN if index in (1, -1, 3) else BLUE))


def persist(candidate):
    global state
    if state_error:
        flash("STATE ERROR - NOT SAVED", "error")
        return False
    try:
        lifelog.validate(candidate)
        State.save("nixos_lifelog", candidate)
    except OSError as exc:
        print("Lifelog save error:", exc)
        flash("SAVE FAILED", "error")
        return False
    state = candidate
    return True


def flash(message, kind="notice"):
    global flash_message, flash_until, flash_kind
    flash_message = message
    flash_until = badge.ticks + 1600
    flash_kind = kind


def selected():
    entries = state["generations"]
    return entries[cursor] if entries else None


def current_entry():
    return next((entry for entry in state["generations"] if entry["gen"] == state["current"]), None)


def new_encounter_id(number):
    seed = machine.unique_id() + ("%d:%d:%d:%d" % (
        number, random.getrandbits(30), random.getrandbits(30),
        random.getrandbits(30))).encode()
    return binascii.hexlify(hashlib.sha256(seed).digest()[:8]).decode()


def open_qr():
    entry = current_entry()
    if entry is not None and "id" not in entry:
        candidate = lifelog.copy_state(state)
        migrated = next(item for item in candidate["generations"] if item["gen"] == entry["gen"])
        migrated["id"] = new_encounter_id(entry["gen"])
        if not persist(candidate):
            set_mode("timeline")
            return
    set_mode("qr")


def set_mode(new_mode):
    global mode, last_input, select_started
    mode = new_mode
    last_input = badge.ticks
    select_started = None


def open_spinner():
    global drafts, chars, slot, prefix_index
    drafts = [(["A"], 0) for _ in lifelog.PREFIXES]
    chars, slot = drafts[0]
    prefix_index = 0
    set_mode("spinner")


def centered(text, y, ink=WHITE, size=16):
    screen.font = body_font
    screen.pen = ink
    while size > 12 and screen.measure_text(text, font_size=size)[0] > screen.width - 24:
        size -= 1
    width, _ = screen.measure_text(text, font_size=size)
    screen.text(text, (screen.width - width) // 2, y, size)
    screen.font = font.nope


def text(label, x, y, ink=WHITE, size=16, max_width=None):
    screen.font = body_font
    screen.pen = ink
    if max_width is None:
        max_width = screen.width - x - 10
    while size > 12 and screen.measure_text(label, font_size=size)[0] > max_width:
        size -= 1
    screen.text(label, x, y, size)
    screen.font = font.nope


def panel(x, y, w, h):
    screen.pen = PANEL
    screen.shape(shape.rounded_rectangle(x, y, w, h, 7))


def arrow(cx, cy, d, ink):
    screen.pen = ink
    screen.shape(shape.custom([vec2(cx - 5 * d, cy - 6), vec2(cx - 5 * d, cy + 6), vec2(cx + 6 * d, cy)]))


def dpad(cx, cy, lit_vertical=False, lit_left=None, lit_right=None, size=7):
    # Small touch-pad D-pad. Lit arms use the colour of the action they trigger.
    for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (0, 1)):
        ink = PAD_OFF
        if dy and lit_vertical:
            ink = CYAN
        elif dx < 0 and lit_left:
            ink = lit_left
        elif dx > 0 and lit_right:
            ink = lit_right
        screen.pen = ink
        screen.shape(shape.rectangle(cx + dx * size - size // 2, cy + dy * size - size // 2, size, size))


def circle_line(label, y, ink):
    # Centred line with a grey touch-pad circle icon in front of it.
    screen.font = body_font
    width, _ = screen.measure_text(label, font_size=16)
    screen.font = font.nope
    left = (screen.width - width - 18) // 2
    screen.pen = MUTED
    screen.shape(shape.circle(left + 6, y + 9, 6))
    text(label, left + 18, y, ink)


def pad_strip(labels):
    # Flipped: the touch pad sits below the screen, D-pad on the left and the
    # Select circle on the right (180 degrees from upright; user's photo,
    # 2026-12-02). Mirror that layout so each hint sits by its control.
    y = 214
    dpad(22, y + 8, lit_left=CYAN if labels[0] else None, lit_right=BLUE if labels[1] else None)
    x = 44
    for i, d in ((0, -1), (1, 1)):
        if labels[i]:
            arrow(x + 6, y + 8, d, (CYAN, BLUE)[i])
            text(labels[i], x + 16, y, WHITE, size=15, max_width=80)
            screen.font = body_font
            x += 16 + screen.measure_text(labels[i], font_size=15)[0] + 14
            screen.font = font.nope
    if labels[2]:
        screen.pen = GREEN
        screen.shape(shape.circle(screen.width - 18, y + 8, 7))
        screen.font = body_font
        width, _ = screen.measure_text(labels[2], font_size=15)
        screen.font = font.nope
        text(labels[2], screen.width - 32 - width, y, WHITE, size=15)


def updown_hint(verb, y):
    where = "PAD" if badge.upside_down() else "SIDE"
    centered("%s UP / DOWN: %s" % (where, verb), y, MUTED)


def button_hints(labels):
    if badge.upside_down():
        pad_strip(labels)
        return
    screen.font = body_font
    for i, label in enumerate(labels):
        x = (screen.width * 59 / 320, screen.width / 2, screen.width * 261 / 320)[i]
        screen.pen = WHITE if label else MUTED
        caption = label or "NONE"
        size = 16
        while size > 12 and screen.measure_text(caption, font_size=size)[0] > 76:
            size -= 1
        width, _ = screen.measure_text(caption, font_size=size)
        screen.text(caption, x - width / 2, 208, size)
        screen.pen = (CYAN, BLUE, GREEN)[i] if label else MUTED
        screen.shape(shape.circle(x, 232, 4))
    screen.font = font.nope


def side_hints():
    if badge.upside_down():
        return
    for label, y, ink in ((side_labels[0], 65, CYAN), (side_labels[1], 176, BLUE)):
        screen.pen = brush.image(label)
        area = shape.rectangle(0, 0, label.width, label.height)
        area.transform = mat3().translate(screen.width - 22, y + label.width / 2).rotate(-90)
        screen.shape(area)
        screen.pen = ink
        screen.shape(shape.circle(screen.width - 3, y, 3))


def snowflake(cx, cy, radius, rotation, hue=None):
    for index, (arm, ink) in enumerate(arms):
        arm.transform = mat3().translate(cx, cy).rotate(rotation * 180 / math.pi).scale(radius / 220, radius / 220)
        screen.pen = ink if hue is None else color.hsv(int(hue + index * 43) % 256, 210, 245)
        screen.shape(arm)


def attention():
    """True during the periodic colour burst on the idle screen (a conversation starter)."""
    return mode == "attract" and badge.ticks % ATTENTION_EVERY_MS < ATTENTION_MS


def draw_attract():
    t = badge.ticks / 1000
    screen.pen = GLOW
    screen.shape(shape.circle(160, 101, 69))
    screen.pen = GLOW_INNER
    screen.shape(shape.circle(160, 101, 55))
    screen.font = font.nope
    screen.pen = CYAN
    width, _ = screen.measure_text("NIXOS LIFELOG", 2)
    screen.text("NIXOS LIFELOG", (screen.width - width) / 2, 15, 2)
    battery_icon(286, 8, label=True)
    if attention():
        burst = (badge.ticks % ATTENTION_EVERY_MS) / ATTENTION_MS
        snowflake(160, 101, 50 + 6 * math.sin(burst * math.pi), t * 0.9, hue=burst * 512)
    else:
        snowflake(160, 101, 48 + 2 * math.sin(t * 2), t * 0.06)
    panel(23, 160, 274, 30)
    centered("CHOOSE AN EXPERIENCE", 167, WHITE, size=17)
    entry = state["generations"][-1] if state["generations"] else None
    left = lifelog.CAPACITY - len(state["generations"])
    if left <= 3 and lifelog.unpublished_count(state):
        centered("BADGE FULL - PUBLISH TO ADD MORE" if left <= 0 else
                 "%d SLOTS LEFT - PUBLISH SOON" % left, 190, ORANGE)
    else:
        centered("LATEST  %s:%s" % (entry["prefix"], entry["tag"]) if entry else
                 "YOUR FIRST ENCOUNTER AWAITS", 190, CYAN)
    button_hints(("TIMELINE", "QR", "ADD"))


def draw_header(title, sub):
    text(title, 14, 10, CYAN, size=18)
    text("BACK PAD: START", 207, 13, MUTED, size=13, max_width=103)
    text(sub, 14, 30, MUTED)
    screen.pen = BLUE
    screen.line(14, 48, 306, 48)


def draw_timeline():
    current = state["current"]
    draw_header("NIXOS LIFELOG", "GEN %s  /  %d OF %d STORED  /  %d TO PUBLISH" % (
        current or "--", len(state["generations"]), lifelog.CAPACITY,
        lifelog.unpublished_count(state)))
    entries = state["generations"]
    if not entries:
        centered("No encounters yet", 90, WHITE)
        centered("Use ADD below to get started", 113, MUTED)
    else:
        by_id = {item["gen"]: item for item in entries}
        active_chain = set()
        node = current
        while node is not None and node in by_id:  # a dropped parent lives on GitHub
            active_chain.add(node)
            node = by_id[node]["parent"]
        start = max(0, min(cursor - 2, len(entries) - 4))
        for i in range(start, min(len(entries), start + 4)):
            item = entries[i]
            y = 59 + (i - start) * 31
            if i == cursor:
                panel(11, y - 3, 248, 28)
            branch = item["gen"] not in active_chain
            x = 35 if branch else 23
            ink = CYAN if item["gen"] == current else (ORANGE if branch else MUTED)
            screen.pen = BLUE
            screen.line(x, y - 4, x, y + 28)
            if branch:
                screen.line(23, y - 4, x, y + 10)
            screen.pen = ink
            screen.shape(shape.circle(x, y + 10, 4))
            if not item["root"]:
                # Hollow dot: kept as an ancestor, but no longer a rollback root.
                screen.pen = PANEL if i == cursor else BG
                screen.shape(shape.circle(x, y + 10, 2))
            label = "GEN %02d   %s:%s" % (item["gen"], item["prefix"], item["tag"])
            if item["gen"] == current:
                label += "  *"
            text(label, 50, y + 4, ink, max_width=145)
            text(item["hash"], 198, y + 4, MUTED, size=13, max_width=60)
    updown_hint("BROWSE", 185)
    side_hints()
    button_hints(("ACTIONS", "VIEWS", "ADD"))


def draw_spinner():
    prefix = lifelog.PREFIXES[prefix_index]
    maximum = lifelog.new_tag_max(prefix)
    category = lifelog.CATEGORY_LABELS[prefix].upper()
    draw_header("NEW ENCOUNTER", "%s  /  %s" % (prefix, category))
    if prefix == "MET":
        centered("ENTER 2 INITIALS", 58, CYAN)
    else:
        centered("ENTER A CODE  (2-%d)" % maximum, 58, CYAN)
    width = maximum * 32 - 4
    left = (screen.width - width) // 2
    for i in range(maximum):
        x = left + i * 32
        screen.pen = BLUE if i == slot else PANEL
        screen.shape(shape.rounded_rectangle(x, 81, 28, 38, 4))
        if i < len(chars):
            screen.font = font.ziplock
            screen.pen = WHITE if i == slot else CYAN
            w, _ = screen.measure_text(chars[i])
            screen.text(chars[i], x + (28 - w) / 2, 87)
            screen.font = font.nope
    # Name the control under the holder's thumbs: side buttons + NEXT upright,
    # touch-pad arrows + circle (SELECT) when flipped.
    if badge.upside_down():
        # Put the D-pad right beside the letters it changes.
        dpad(left - 30, 100, lit_vertical=True, size=9)
        centered("UP / DOWN: CHANGE LETTER", 130, WHITE)
        circle_line("TAP CIRCLE: NEXT LETTER", 152, CYAN)
        if len(chars) >= 2:
            circle_line("HOLD CIRCLE: SAVE", 174, WHITE)
    else:
        # Same D-pad icon as flipped, on the side-button edge of the letters.
        # Right of the letters when it fits clear of the UP/DOWN labels; the
        # 6-box Session code leaves no room there, so use the left side instead.
        right_x = left + width + 30
        dpad(right_x if right_x <= screen.width - 60 else left - 30, 100, lit_vertical=True, size=9)
        centered("SIDE UP / DOWN: CHANGE LETTER", 130, WHITE)
        centered("TAP NEXT: NEXT LETTER", 152, CYAN)
        if len(chars) >= 2:
            centered("HOLD NEXT: SAVE", 174, WHITE)
    side_hints()
    button_hints(("BACK", "CATEGORY", "NEXT"))


def draw_menu():
    draw_header("PROFILE ACTIONS", "Choose an action")
    target = selected()
    for index, name in enumerate(menu_items):
        if name == "Roll back" and target:
            name = "Roll back to GEN %02d" % target["gen"]
        elif name == "Delete current" and state["current"] is not None:
            name = "Delete GEN %02d (current)" % state["current"]
        y = 53 + index * 19
        if index == menu_index:
            panel(14, y - 2, 245, 19)
        text(("> " if index == menu_index else "  ") + name, 23, y, CYAN if index == menu_index else WHITE,
             size=15)
    updown_hint("CHOOSE", 188)
    side_hints()
    button_hints(("BACK", "", "OPEN"))


def draw_confirm():
    draw_header("CONFIRM ACTION", "No changes until you confirm")
    if confirm_action == "rollback":
        entry = selected()
        centered("Switch current generation to", 75)
        centered("GEN %02d  %s:%s?" % (entry["gen"], entry["prefix"], entry["tag"]), 103, CYAN)
        centered("Later generations remain available.", 143, MUTED)
    elif confirm_action == "sleep":
        centered("Turn the badge off?", 75)
        centered("Press any button to wake it.", 103, CYAN)
        centered("Your encounters are saved.", 143, MUTED)
    elif confirm_action == "delete":
        entry = current_entry()
        centered("Delete current generation", 70)
        centered("GEN %02d  %s:%s?" % (entry["gen"], entry["prefix"], entry["tag"]), 98, ORANGE)
        if entry["parent"] is None:
            centered("The timeline will be empty.", 133, MUTED)
        else:
            centered("GEN %02d becomes current again." % entry["parent"], 133, MUTED)
        centered("This can't be undone.", 155, MUTED)
    else:
        roots, count = lifelog.gc_summary(state)
        centered("Remove %d old profile roots?" % roots, 70)
        centered("%d unreachable entries deleted" % count, 99, ORANGE)
        centered("Only GEN %02d stays a rollback root." % state["current"], 133, MUTED)
        centered("Ancestors are kept, without rollback.", 155, MUTED)
    button_hints(("CANCEL", "", "CONFIRM"))


def draw_code():
    draw_header("CONFIGURATION.NIX", "ILLUSTRATIVE  /  NOT A REAL STORE PATH")
    entry = next((e for e in state["generations"] if e["gen"] == state["current"]), None)
    text("{", 20, 66, MUTED)
    if entry:
        text('  lifelog.generation = %d;' % entry["gen"], 20, 85, CYAN)
        text('  lifelog.tag = "%s:%s";' % (entry["prefix"], entry["tag"]), 20, 106, WHITE)
        text('  # id: %s' % entry["hash"], 20, 127, MUTED)
    else:
        text("  # No current generation", 20, 85, MUTED)
    text("}", 20, 150, MUTED)
    button_hints(("TIMELINE", "QR", ""))


def draw_qr():
    global qr, qr_url
    entry = current_entry()
    draw_header("YOUR KEEPSAKE" if entry else "PROJECT QR",
                "GEN %d  /  %s:%s" % (entry["gen"], entry["prefix"], entry["tag"])
                if entry else "SCAN TO VISIT THE PROJECT")
    url = lifelog.encounter_url(entry) if entry else URL
    if qr is None or qr_url != url:
        qr = image.qr(url, image.QR_LOW, 2)
        qr_url = url
    screen.pen = WHITE
    screen.rectangle(89, 55, 142, 142)
    screen.blit(qr, rect(0, 0, qr.width, qr.height), rect(95, 61, 130, 130))
    snowflake(51, 125, 23, 0)
    snowflake(269, 125, 23, 0)
    if entry:
        text("SCAN", 33, 158, CYAN, size=14)
    button_hints(("TIMELINE", "START", "NEW"))


def draw_gesture():
    draw_header("NIX FLOURISH", "A LITTLE MOTION MAGIC")
    instructions = ("Tilt left", "Tilt right", "Return upright", "Flourish complete!")
    centered(instructions[gesture_step], 94, CYAN)
    centered("%d / 3" % min(gesture_step + 1, 3), 128, WHITE)
    button_hints(("CANCEL", "", ""))


def draw_gc_ready():
    draw_header("GARBAGE COLLECTION", "SIMULATION  /  NO AUTOMATIC DELETION")
    centered("Give the badge a shake", 77, CYAN)
    centered("or press SELECT to preview", 103, WHITE)
    centered("Nothing is deleted without confirmation.", 145, MUTED)
    button_hints(("CANCEL", "", "PREVIEW"))


def go_to_sleep():
    """Power down until any button is pressed (firmware powman.sleep). State is
    already saved after every change. Holding RESET until the lights fade does
    the same from anywhere."""
    badge.caselights(0)
    try:
        import powman
        powman.sleep()  # does not return on hardware
    except (ImportError, AttributeError, OSError):
        pass
    flash("SLEEP ISN'T AVAILABLE HERE", "error")  # e.g. in the simulator
    set_mode("attract")


def record_published(snapshot):
    """Mark the published generations so the badge may drop them later to make room."""
    if not snapshot["generations"]:
        return
    candidate = lifelog.copy_state(state)
    top = max(item["gen"] for item in snapshot["generations"])
    candidate["published"] = max(lifelog.published_upto(candidate), top)
    persist(candidate)


def stop_sync():
    global sync_auth, sync_prepared, sync_waiting, sync_bridge
    if sync_auth is not None:
        sync_auth.cancel()
    sync_auth = None
    sync_prepared = None
    sync_waiting = False
    if sync_bridge is not None:
        sync_bridge.close()
        sync_bridge = None


def sync_failed(message):
    global sync_error
    stop_sync()
    sync_error = message
    set_mode("sync_error")


def start_sync(now):
    global sync_wifi, sync_started, sync_wifi_failure, sync_method
    global sync_ntp_tries, sync_ntp_next
    stop_sync()
    if sync_wifi is not None:
        sync_wifi.disconnect()
    sync_wifi = None
    sync_started = now
    sync_wifi_failure = 0
    sync_ntp_tries = 0
    sync_ntp_next = 0
    sync_method = "wifi"
    set_mode("sync_connect")


def start_usb_sync(now):
    global sync_bridge, sync_started, sync_waiting, sync_method
    import usb_bridge
    stop_sync()
    sync_bridge = usb_bridge.Bridge()
    sync_method = "usb"
    sync_started = now
    sync_waiting = True
    set_mode("sync_usb_check")


def draw_sync():
    draw_header("PUBLISH TO GITHUB", "PUBLIC REPOSITORY  /  OPTIONAL")
    if mode == "sync_connect":
        centered("Connecting to Wi-Fi...", 86, CYAN)
        centered("Back cancels", 122, MUTED)
    elif mode == "sync_start":
        centered("Starting secure GitHub sign-in...", 95, CYAN)
    elif mode == "sync_auth":
        centered("On your phone, open:", 58, MUTED)
        centered("github.com/login/device", 82, WHITE, 19)
        centered(sync_auth.user_code, 116, CYAN, 26)
        centered("Sign in and enter this code", 155, MUTED)
    elif mode == "sync_check":
        centered("Checking repository access...", 95, CYAN)
    elif mode == "sync_review":
        entries = sync_prepared["snapshot"]["generations"]
        pages = (len(entries) + 2) // 3
        centered("PUBLIC: %d ENCOUNTERS  /  %d OF %d" %
                 (len(entries), sync_page + 1, pages), 56, ORANGE, 16)
        for index, entry in enumerate(entries[sync_page * 3:sync_page * 3 + 3]):
            text("%02d  %s  %s" % (entry["gen"],
                 lifelog.CATEGORY_LABELS[entry["prefix"]], entry["tag"]),
                 24, 81 + index * 26, WHITE, 16, 270)
        centered("Tags, IDs and timeline become public", 169, MUTED, 14)
        button_hints(("PREV", "NEXT" if sync_page + 1 < pages else "",
                      "REVIEW" if sync_page + 1 == pages else ""))
    elif mode == "sync_confirm":
        centered("Publish to cshirley14/badge-gh?", 67, WHITE, 17)
        centered("This replaces the public timeline.", 98, ORANGE, 16)
        centered("Hold CONFIRM to publish", 138, CYAN, 16)
        button_hints(("CANCEL", "", "CONFIRM"))
    elif mode == "sync_upload":
        centered("Publishing approved snapshot...", 95, CYAN)
    elif mode == "sync_done":
        centered("Published to GitHub", 75, GREEN, 20)
        centered("The Nix build starts on GitHub.", 110, WHITE, 16)
        centered("The website updates after the build.", 137, MUTED, 14)
        button_hints(("DONE", "", ""))
    elif mode == "sync_usb_check":
        centered("Connecting through your laptop...", 75, CYAN, 16)
        centered("Keep the USB bridge running", 111, MUTED, 15)
    elif mode == "sync_error":
        centered("Could not publish", 70, ORANGE, 20)
        centered(sync_error, 108, WHITE, 15)
        centered("No confirmation of publication.", 142, MUTED, 14)
        button_hints(("BACK", "", "RETRY"))


def update_sync(now):
    global sync_auth, sync_wifi, sync_prepared, sync_page, sync_waiting, select_started
    global sync_wifi_failure, sync_started, sync_ntp_tries, sync_ntp_next
    try:
        if mode == "sync_connect":
            if now - sync_started > 45000:
                if sync_wifi_failure == -2:
                    sync_failed("Wi-Fi network not found.")
                elif sync_wifi_failure == -3:
                    sync_failed("Check Wi-Fi password.")
                else:
                    sync_failed("Wi-Fi connection timed out.")
                return
            if sync_wifi is None:
                import wifi
                sync_wifi = wifi
                sync_wifi.connect(timeout=15, retries=2)
            if sync_wifi.connect():
                import time
                if time.gmtime()[0] < 2026:
                    # The RTC starts at 2021 after boot; TLS needs real time.
                    # The default 1 s NTP timeout can miss right after joining,
                    # so allow 3 s and retry on later frames (as apps/system does).
                    if now < sync_ntp_next:
                        return
                    import ntptime
                    ntptime.timeout = 3
                    try:
                        ntptime.settime()
                    except OSError:
                        sync_ntp_tries += 1
                        if sync_ntp_tries >= NTP_ATTEMPTS:
                            sync_failed("Could not set clock (NTP).")
                        else:
                            sync_ntp_next = now + 1000
                        return
                import github_sync
                import github_transport
                sync_auth = github_sync.DeviceAuthorization(github_transport.post)
                set_mode("sync_start")
                sync_waiting = True
            else:
                status = sync_wifi.status()[0]
                if status < 0:
                    sync_wifi_failure = status
        elif mode == "sync_start":
            if sync_waiting:
                sync_waiting = False
            else:
                sync_auth.start(now)
                set_mode("sync_auth")
        elif mode == "sync_auth":
            result = sync_auth.poll(now)
            if result == "authorized":
                set_mode("sync_check")
                sync_waiting = True
            elif result in ("expired", "denied"):
                sync_failed("Sign-in %s. Try again." % result)
        elif mode == "sync_check":
            if sync_waiting:
                sync_waiting = False
            else:
                import github_publish
                import github_transport
                github_transport.check_repository_access(sync_auth.token)
                # Each publish adds a new batch file; GitHub keeps every batch.
                path = github_transport.batch_path()
                status, metadata = github_transport.repository_request(
                    "GET", sync_auth.token, path=path)
                sync_prepared = github_publish.prepare(state, status, metadata)
                sync_prepared["path"] = path
                sync_page = 0
                set_mode("sync_review")
        elif mode == "sync_usb_check":
            if now - sync_started > 45000:
                sync_failed("Laptop bridge not responding.")
            elif sync_waiting:
                sync_bridge.send("check")
                sync_waiting = False
            else:
                reply = sync_bridge.receive()
                if reply is not None:
                    import github_publish
                    sync_prepared = github_publish.prepare(state, reply.get("status"), reply.get("metadata"))
                    sync_page = 0
                    set_mode("sync_review")
        elif mode == "sync_review":
            pages = (len(sync_prepared["snapshot"]["generations"]) + 2) // 3
            if badge.pressed(BUTTON_LEFT):
                sync_page = max(0, sync_page - 1)
            elif badge.pressed(BUTTON_RIGHT):
                sync_page = min(pages - 1, sync_page + 1)
            elif badge.pressed(BUTTON_SELECT) and sync_page == pages - 1:
                set_mode("sync_confirm")
        elif mode == "sync_confirm":
            if badge.pressed(BUTTON_LEFT):
                set_mode("sync_review")
            elif badge.pressed(BUTTON_SELECT):
                select_started = now
            elif select_started is not None and badge.held(BUTTON_SELECT) and now - select_started >= 1200:
                set_mode("sync_upload")
                sync_waiting = True
            elif badge.released(BUTTON_SELECT):
                select_started = None
        elif mode == "sync_upload":
            if sync_waiting:
                if sync_method == "usb":
                    sync_bridge.send("publish", state=sync_prepared["snapshot"],
                                     sha=sync_prepared["sha"], confirmed=True)
                    sync_started = now
                sync_waiting = False
            elif sync_method == "usb":
                reply = sync_bridge.receive()
                if reply is not None:
                    record_published(sync_prepared["snapshot"])
                    stop_sync()
                    set_mode("sync_done")
                elif now - sync_started > 60000:
                    sync_failed("Check GitHub before retrying.")
            else:
                import github_publish
                import github_transport
                github_publish.publish(sync_prepared, sync_auth.token, github_transport.repository_request)
                record_published(sync_prepared["snapshot"])
                stop_sync()
                set_mode("sync_done")
        elif mode in ("sync_done", "sync_error"):
            if badge.pressed(BUTTON_LEFT):
                set_mode("timeline")
            elif mode == "sync_error" and badge.pressed(BUTTON_SELECT):
                if sync_method == "usb":
                    start_usb_sync(now)
                else:
                    start_sync(now)
    except (OSError, ValueError, ImportError) as exc:
        message = str(exc)
        if message.startswith("GitHub request failed (HTTP "):
            sync_failed(message)
        elif message == "Badge clock is not set":
            sync_failed("Badge clock is not set.")
        elif message == "No encounters to publish":
            sync_failed(message)
        elif message == "GitHub App lacks public repository access":
            sync_failed("Check GitHub App access.")
        else:
            sync_failed("Connection or sign-in failed.")


def read_battery():
    """Refresh the cached battery reading at most every 30 s (also drives light caps)."""
    global battery_checked_at, light_limit, battery_pct, battery_charging
    if badge.ticks - battery_checked_at < 30000:
        return
    battery_checked_at = badge.ticks
    try:
        battery_pct = max(0, min(100, int(badge.battery_level())))
        battery_charging = bool(badge.is_charging())
    except (AttributeError, TypeError, ValueError, OSError):
        battery_pct = None
        return
    light_limit = 0.18 if battery_pct <= 20 and not battery_charging else 0.45


def battery_icon(x, y, label=False):
    """Small battery gauge at (x, y); orange at 20% or less; bolt while charging."""
    if battery_pct is None:
        return
    low = battery_pct <= 20 and not battery_charging
    ink = ORANGE if low else (GREEN if battery_charging else MUTED)
    screen.pen = ink
    screen.shape(shape.rounded_rectangle(x, y, 22, 11, 2))
    screen.shape(shape.rectangle(x + 22, y + 3, 2, 5))
    screen.pen = BG
    screen.shape(shape.rectangle(x + 1.5, y + 1.5, 19, 8))
    screen.pen = ink
    screen.shape(shape.rectangle(x + 3, y + 3, max(1, round(16 * battery_pct / 100)), 5))
    if battery_charging:
        screen.pen = WHITE
        screen.shape(shape.custom([vec2(x + 12, y + 1), vec2(x + 8, y + 6), vec2(x + 11, y + 6),
                                   vec2(x + 10, y + 10), vec2(x + 14, y + 5), vec2(x + 11, y + 5)]))
    if label:
        caption = "%d%%" % battery_pct
        screen.font = body_font
        width, _ = screen.measure_text(caption, font_size=12)
        screen.font = font.nope
        text(caption, x + 12 - width / 2, y + 13, ink, size=12)


def lights():
    read_battery()
    if idle():
        # Battery saver: lights off; the screen wakes to full only for the burst.
        if FULL_BACKLIGHT is not None:
            set_screen(FULL_BACKLIGHT if attention() else min(DIM_PERCENT, FULL_BACKLIGHT))
        badge.caselights(0)
        return
    set_screen(FULL_BACKLIGHT)
    if attention():
        # The case LEDs are white only, so the burst is a fast sparkle chase.
        phase = int(badge.ticks / 90) % 4
        badge.caselights(*(min(light_limit, 0.45 if (i + phase) % 4 < 2 else 0.04) for i in range(4)))
    elif mode == "attract":
        t = badge.ticks / 1000
        phase = int(t * 2) % 4
        badge.caselights(*(min(light_limit, 0.05 + (0.3 if i == phase else 0)) for i in range(4)))
    elif badge.ticks < flash_until:
        phase = int(badge.ticks / 130) % 4
        if flash_kind == "gc":
            levels = (0.4 if i == phase else 0.03 for i in range(4))
        elif flash_kind == "rollback":
            levels = (0.4 if i == 3 - phase else 0.03 for i in range(4))
        else:
            levels = (0.4 if (i + phase) % 2 else 0.08 for i in range(4))
        badge.caselights(*(min(light_limit, value) for value in levels))
    else:
        entry = next ( (e for e in state["generations"] if e["gen"] == state["current"]), None)
        if entry:
            value = int(entry["hash"], 16)
            badge.caselights(*(min(light_limit, 0.05 + ((value >> (i * 4)) & 15) / 40) for i in range(4)))
        else:
            badge.caselights(0.05)


def update():
    global last_input, cursor, page, menu_index, prefix_index, chars, slot, drafts
    global select_started, confirm_action, gesture_step, gesture_baseline
    global gesture_started, shake_cooldown
    now = badge.ticks
    pressed = badge.pressed()
    if pressed:
        last_input = now
    if badge.pressed(BUTTON_BACK) and mode != "sync_upload":
        if mode != "attract":
            stop_sync()
            set_mode("attract")
    elif mode == "attract":
        if badge.pressed(BUTTON_SELECT):
            open_spinner()
        elif badge.pressed(BUTTON_RIGHT):
            open_qr()
        elif pressed:
            set_mode("timeline")
    elif mode == "timeline":
        if now - last_input >= IDLE_MS:
            set_mode("attract")
        elif badge.pressed(BUTTON_UP):
            cursor = max(0, cursor - 1)
        elif badge.pressed(BUTTON_DOWN):
            cursor = min(max(0, len(state["generations"]) - 1), cursor + 1)
        elif badge.pressed(BUTTON_SELECT):
            open_spinner()
        elif badge.pressed(BUTTON_LEFT) or badge.pressed(BUTTON_MENU):
            menu_index = 0
            set_mode("menu")
        elif badge.pressed(BUTTON_RIGHT):
            set_mode("code")
    elif mode == "spinner":
        if badge.pressed(BUTTON_LEFT):
            set_mode("timeline")
        elif badge.pressed(BUTTON_RIGHT) or badge.pressed(BUTTON_MENU):
            drafts[prefix_index] = (chars, slot)
            prefix_index = (prefix_index + 1) % len(lifelog.PREFIXES)
            chars, slot = drafts[prefix_index]
        elif badge.pressed(BUTTON_UP) or badge.pressed(BUTTON_DOWN):
            n = lifelog.ALPHABET.index(chars[slot])
            chars[slot] = lifelog.ALPHABET[(n + (1 if badge.pressed(BUTTON_UP) else -1)) % len(lifelog.ALPHABET)]
        if mode == "spinner":
            if badge.pressed(BUTTON_SELECT):
                select_started = now
            if select_started is not None and badge.held(BUTTON_SELECT) and now - select_started >= HOLD_MS:
                select_started = None
                if len(chars) >= 2:
                    try:
                        candidate = lifelog.copy_state(state)
                        lifelog.add_generation(candidate, lifelog.PREFIXES[prefix_index],
                                               "".join(chars), new_encounter_id(candidate["next_gen"]))
                        if persist(candidate):
                            flash("SIMULATED BUILD COMPLETE", "build")
                            cursor = len(state["generations"]) - 1
                            open_qr()
                    except ValueError as exc:
                        flash(str(exc), "error")
                else:
                    flash("ENTER AT LEAST 2 CHARACTERS", "error")
            elif badge.released(BUTTON_SELECT) and select_started is not None:
                select_started = None
                if slot + 1 < lifelog.new_tag_max(lifelog.PREFIXES[prefix_index]):
                    chars.append("A")
                    slot += 1
                else:
                    flash("HOLD SELECT TO SAVE")
    elif mode == "menu":
        if badge.pressed(BUTTON_UP):
            menu_index = (menu_index - 1) % len(menu_items)
        elif badge.pressed(BUTTON_DOWN):
            menu_index = (menu_index + 1) % len(menu_items)
        elif badge.pressed(BUTTON_LEFT):
            set_mode("timeline")
        elif badge.pressed(BUTTON_SELECT):
            action = menu_items[menu_index]
            if action == "USB-C publish":
                start_usb_sync(now)
            elif action == "Wi-Fi publish":
                if state_error:
                    flash("STATE ERROR - NOT PUBLISHED", "error")
                    set_mode("timeline")
                elif not state["generations"]:
                    flash("NO GENERATIONS YET")
                    set_mode("timeline")
                else:
                    start_sync(now)
            elif action == "Nix flourish":
                gesture_step = 0
                gesture_baseline = badge.imu()[0]
                gesture_started = now
                set_mode("gesture")
            elif action == "Sleep (turn off)":
                confirm_action = "sleep"
                set_mode("confirm")
            elif not state["generations"]:
                flash("NO GENERATIONS YET")
                set_mode("timeline")
            elif action == "Delete current":
                if lifelog.delete_current_problem(state):
                    flash(lifelog.delete_current_problem(state), "error")
                    set_mode("timeline")
                else:
                    confirm_action = "delete"
                    set_mode("confirm")
            elif action == "Roll back" and lifelog.rollback_problem(state, selected()["gen"]):
                flash(lifelog.rollback_problem(state, selected()["gen"]), "error")
                set_mode("timeline")
            elif action == "Collect garbage" and lifelog.gc_summary(state) == (0, 0):
                flash("NOTHING TO COLLECT")
                set_mode("timeline")
            elif action == "Collect garbage":
                shake_cooldown = now + 800
                set_mode("gc_ready")
            elif action == "Roll back":
                confirm_action = "rollback"
                set_mode("confirm")
    elif mode == "gc_ready":
        if badge.pressed(BUTTON_LEFT):
            set_mode("timeline")
        else:
            ax, ay, az, _, _, _ = badge.imu()
            shaken = now > shake_cooldown and ax * ax + ay * ay + az * az > 32000 * 32000
            if badge.pressed(BUTTON_SELECT) or shaken:
                confirm_action = "gc"
                set_mode("confirm")
    elif mode == "confirm":
        if badge.pressed(BUTTON_LEFT):
            set_mode("timeline")
        elif badge.pressed(BUTTON_SELECT) and confirm_action == "sleep":
            go_to_sleep()
        elif badge.pressed(BUTTON_SELECT):
            candidate = lifelog.copy_state(state)
            if confirm_action == "rollback":
                lifelog.switch_generation(candidate, selected()["gen"])
                message = "GENERATION SWITCHED"
            elif confirm_action == "delete":
                deleted = lifelog.delete_current(candidate)
                message = "DELETED GEN %02d" % deleted
            else:
                roots, _ = lifelog.gc_summary(candidate)
                removed = lifelog.collect(candidate)
                message = "REMOVED %d ROOTS, %d ENTRIES" % (roots, len(removed))
            if persist(candidate):
                gens = [e["gen"] for e in state["generations"]]
                if confirm_action == "delete" and state["current"] in gens:
                    cursor = gens.index(state["current"])
                else:
                    cursor = max(0, min(cursor, len(gens) - 1))
                flash(message, confirm_action)
            set_mode("timeline")
    elif mode == "code":
        if badge.pressed(BUTTON_RIGHT):
            open_qr()
        elif badge.pressed(BUTTON_LEFT):
            set_mode("timeline")
    elif mode == "qr":
        if badge.pressed(BUTTON_RIGHT):
            set_mode("attract")
        elif badge.pressed(BUTTON_LEFT):
            set_mode("timeline")
        elif badge.pressed(BUTTON_SELECT):
            open_spinner()
    elif mode == "gesture":
        if badge.pressed(BUTTON_LEFT):
            set_mode("timeline")
        elif now - gesture_started > 12000:
            flash("FLOURISH TIMED OUT")
            set_mode("timeline")
        elif gesture_step < 3:
            offset = badge.imu()[0] - gesture_baseline
            if (gesture_step == 0 and offset < -5000 or
                    gesture_step == 1 and offset > 5000 or
                    gesture_step == 2 and abs(offset) < 2000):
                gesture_step += 1
                if gesture_step == 3:
                    flash("NIX FLOURISH!")
                    set_mode("timeline")
    elif mode.startswith("sync_"):
        update_sync(now)

    screen.pen = BG
    screen.clear()
    if mode == "attract":
        draw_attract()
    elif mode == "timeline":
        draw_timeline()
    elif mode == "spinner":
        draw_spinner()
    elif mode == "menu":
        draw_menu()
    elif mode == "confirm":
        draw_confirm()
    elif mode == "code":
        draw_code()
    elif mode == "qr":
        draw_qr()
    elif mode == "gesture":
        draw_gesture()
    elif mode == "gc_ready":
        draw_gc_ready()
    elif mode.startswith("sync_"):
        draw_sync()
    if state_error and now >= flash_until:
        text("STATE ERROR - DATA NOT SAVED", 14, 224, ORANGE)
    if now < flash_until and mode == "timeline":
        progress = max(0, min(1, 1 - (flash_until - now) / 1600))
        if flash_kind == "build":
            screen.pen = CYAN
            screen.rectangle(0, 0, int(screen.width * progress), 3)
            screen.rectangle(0, screen.height - 3, int(screen.width * progress), 3)
        elif flash_kind == "gc":
            screen.pen = ORANGE
            for i in range(12):
                x = 120 + (i * 43 % 90) - 45
                y = 55 + int(progress * (55 + i * 5))
                screen.shape(shape.circle(x, y, 2))
        elif flash_kind == "rollback":
            screen.pen = CYAN
            screen.line(10, int(160 - progress * 100), 310, int(160 - progress * 100))
    if now < flash_until and mode in ("timeline", "spinner", "attract"):
        panel(24, 178, 272, 25)
        centered(flash_message, 184, ORANGE if flash_kind == "error" else GREEN)
    lights()


def set_screen(percent):
    """Change the live backlight without saving it (Settings owns the saved value)."""
    global backlight_now
    if _bw is None or FULL_BACKLIGHT is None or percent == backlight_now:
        return
    try:
        _bw.set_backlight(percent)
        backlight_now = percent
    except (AttributeError, TypeError, ValueError, OSError):
        pass


def idle():
    return badge.ticks - last_input >= IDLE_DIM_MS


def on_exit():
    set_screen(FULL_BACKLIGHT)
    badge.caselights(*saved_lights)
    badge.autorotate(previous_autorotate)


run(update)
