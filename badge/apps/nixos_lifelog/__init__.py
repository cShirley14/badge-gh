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
menu_items = ("Roll back", "Collect garbage", "Nix flourish")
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
qr = None
qr_url = None
gesture_step = 0
gesture_baseline = 0
gesture_started = 0
shake_cooldown = 0
saved_lights = badge.caselights()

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


def button_hints(labels):
    if badge.upside_down():
        centered("TURN UPRIGHT FOR BUTTON GUIDE", 218, MUTED)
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


def snowflake(cx, cy, radius, rotation):
    for arm, ink in arms:
        arm.transform = mat3().translate(cx, cy).rotate(rotation * 180 / math.pi).scale(radius / 220, radius / 220)
        screen.pen = ink
        screen.shape(arm)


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
    snowflake(160, 101, 48 + 2 * math.sin(t * 2), t * 0.06)
    panel(23, 160, 274, 30)
    centered("CHOOSE AN EXPERIENCE", 167, WHITE, size=17)
    entry = state["generations"][-1] if state["generations"] else None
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
    draw_header("NIXOS LIFELOG", "SIMULATED PROFILE  /  GEN %s" % (current or "--"))
    entries = state["generations"]
    if not entries:
        centered("No encounters yet", 90, WHITE)
        centered("Use ADD below to get started", 113, MUTED)
    else:
        by_id = {item["gen"]: item for item in entries}
        active_chain = set()
        node = current
        while node is not None:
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
            label = "GEN %02d   %s:%s" % (item["gen"], item["prefix"], item["tag"])
            if item["gen"] == current:
                label += "  *"
            text(label, 50, y + 4, ink, max_width=145)
            text(item["hash"], 198, y + 4, MUTED, size=13, max_width=60)
    centered("SIDE UP / DOWN: BROWSE", 185, MUTED)
    side_hints()
    button_hints(("ACTIONS", "VIEWS", "ADD"))


def draw_spinner():
    prefix = lifelog.PREFIXES[prefix_index]
    maximum = 6 if prefix == "SES" else 3
    category = lifelog.CATEGORY_LABELS[prefix].upper()
    draw_header("NEW ENCOUNTER", "%s  /  %s" % (prefix, category))
    instruction = "INITIALS" if prefix == "MET" else "A CODE"
    centered("ENTER %s  (2-%d)" % (instruction, maximum), 58, CYAN)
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
    if badge.upside_down():
        centered("UP / DOWN: CHANGE LETTER", 130, WHITE)
        centered("SELECT: NEXT LETTER", 152, CYAN)
        if len(chars) >= 2:
            centered("HOLD SELECT: SAVE", 174, WHITE)
    else:
        centered("USE SIDE BUTTONS TO CHANGE", 130, WHITE)
        centered("TAP NEXT: NEXT LETTER", 152, CYAN)
        if len(chars) >= 2:
            centered("HOLD NEXT: SAVE", 174, WHITE)
    side_hints()
    button_hints(("BACK", "CATEGORY", "NEXT"))


def draw_menu():
    draw_header("PROFILE ACTIONS", "Choose an action")
    for index, name in enumerate(menu_items):
        y = 65 + index * 36
        if index == menu_index:
            panel(14, y - 5, 245, 30)
        text(("> " if index == menu_index else "  ") + name, 23, y, CYAN if index == menu_index else WHITE)
    centered("SIDE UP / DOWN: CHOOSE", 181, MUTED)
    side_hints()
    button_hints(("BACK", "", "OPEN"))


def draw_confirm():
    draw_header("CONFIRM ACTION", "No changes until you confirm")
    if confirm_action == "rollback":
        entry = selected()
        centered("Switch current generation to", 75)
        centered("GEN %02d  %s:%s?" % (entry["gen"], entry["prefix"], entry["tag"]), 103, CYAN)
        centered("Later generations remain available.", 143, MUTED)
    else:
        count = len(lifelog.gc_preview(state))
        roots = sum(1 for entry in state["generations"] if entry["root"] and entry["gen"] != state["current"])
        centered("Remove %d old profile roots?" % roots, 70)
        centered("%d unreachable entries collected" % count, 99, ORANGE)
        centered("Referenced ancestors remain.", 133, MUTED)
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


def lights():
    global battery_checked_at, light_limit
    if badge.ticks - battery_checked_at >= 30000:
        battery_checked_at = badge.ticks
        level = badge.battery_level()
        light_limit = 0.18 if level <= 20 and not badge.is_charging() else 0.45
    if mode == "attract":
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
    if badge.pressed(BUTTON_BACK):
        if mode != "attract":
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
                if slot + 1 < (6 if lifelog.PREFIXES[prefix_index] == "SES" else 3):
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
            if menu_index == 2:
                gesture_step = 0
                gesture_baseline = badge.imu()[0]
                gesture_started = now
                set_mode("gesture")
            elif not state["generations"]:
                flash("NO GENERATIONS YET")
                set_mode("timeline")
            elif menu_index == 0 and not selected()["root"]:
                flash("GENERATION IS NOT A PROFILE ROOT")
                set_mode("timeline")
            elif menu_index == 1:
                shake_cooldown = now + 800
                set_mode("gc_ready")
            else:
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
        elif badge.pressed(BUTTON_SELECT):
            candidate = lifelog.copy_state(state)
            if confirm_action == "rollback":
                lifelog.switch_generation(candidate, selected()["gen"])
                message = "GENERATION SWITCHED"
            else:
                removed = lifelog.collect(candidate)
                message = "COLLECTED %d ENTRIES" % len(removed)
            if persist(candidate):
                cursor = max(0, min(cursor, len(state["generations"]) - 1))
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


def on_exit():
    badge.caselights(*saved_lights)


run(update)
