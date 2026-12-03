# Print the logical action for every press for 40 s, with the orientation.
# Use it to learn which physical button sends which action when flipped.
# Run: timeout 60 mpremote connect PORT run button_probe.py
import time

names = {}
for name in ("UP", "DOWN", "LEFT", "RIGHT", "SELECT", "BACK", "MENU", "HOME"):
    value = globals().get("BUTTON_" + name)
    if value is None:
        try:
            import badgeware
            value = getattr(badgeware, "BUTTON_" + name)
        except (ImportError, AttributeError):
            value = None
    if value is not None:
        names[value] = name
try:
    badge
except NameError:
    from badgeware import badge
print("ready: press buttons now (40 s)")
end = time.ticks_add(time.ticks_ms(), 40000)
while time.ticks_diff(end, time.ticks_ms()) > 0:
    badge.poll()
    pressed = badge.pressed()
    if pressed:
        print("upside_down=%s pressed=%s" % (badge.upside_down(),
              sorted(names.get(b, str(b)) for b in pressed)))
    time.sleep_ms(20)
print("done")
