# Read-only badge probe. Run: mpremote connect PORT run badge_probe.py
# Prints clock, Wi-Fi config presence (never the password), and module availability.
import os, time
print("gmtime:", time.gmtime())
print("system files:", sorted(os.listdir("/system")))
try:
    import secrets
    print("WIFI_SSID:", repr(getattr(secrets, "WIFI_SSID", None)))
    print("WIFI_PASSWORD set:", bool(getattr(secrets, "WIFI_PASSWORD", "")))
except Exception as exc:
    print("secrets import failed:", repr(exc))
for name in ("wifi", "ntptime", "powman"):
    try:
        module = __import__(name)
        print(name, "ok:", [n for n in dir(module) if not n.startswith("_")])
    except Exception as exc:
        print(name, "import failed:", repr(exc))
