# Copy /system/secrets.py (editable via USB Disk Mode) to /secrets.py, which the
# firmware's wifi module and system app actually import. Runs on the badge, so
# credentials never cross the serial output. Keeps the old file as /secrets.py.bak.
# Run: timeout 45 mpremote connect PORT run sync_root_secrets.py
import os

with open("/system/secrets.py") as source:
    new = source.read()
try:
    with open("/secrets.py") as current:
        old = current.read()
except OSError:
    old = None
if old == new:
    print("already in sync")
else:
    if old is not None:
        with open("/secrets.py.bak", "w") as backup:
            backup.write(old)
        print("backed up old /secrets.py to /secrets.py.bak (%d bytes)" % len(old))
    with open("/secrets.py", "w") as target:
        target.write(new)
    os.sync() if hasattr(os, "sync") else None
    print("wrote /secrets.py (%d bytes)" % len(new))
