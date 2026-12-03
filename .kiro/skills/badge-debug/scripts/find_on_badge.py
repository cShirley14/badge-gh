# Walk the WHOLE badge filesystem (internal / plus /system, /state) and report
# .py files containing a marker, plus every file touched by the lifelog app.
# Prints paths and sizes only. Run: timeout 90 mpremote connect PORT run find_on_badge.py
import os

MARKERS = (b"LIFELOG/1", b"usb_bridge", b"lifelog")
SKIP = ("/rom",)


def walk(path):
    try:
        entries = os.listdir(path)
    except OSError:
        return
    for name in entries:
        full = (path.rstrip("/") + "/" + name)
        if full in SKIP:
            continue
        try:
            mode = os.stat(full)[0]
        except OSError:
            continue
        if mode & 0x4000:
            yield from walk(full)
        else:
            yield full


hits = 0
for path in walk("/"):
    if not (path.endswith(".py") or path.endswith(".json") or path.endswith(".txt")):
        continue
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        continue
    found = [m.decode() for m in MARKERS if m in data]
    if found:
        hits += 1
        print("%6d  %s  %s" % (len(data), path, ",".join(found)))
print("files with markers:", hits)
