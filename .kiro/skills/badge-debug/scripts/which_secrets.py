# Show which secrets module the badge imports and every candidate file. Never prints values.
# Run: timeout 60 mpremote connect PORT run which_secrets.py
import os, sys
print("cwd:", os.getcwd())
print("sys.path:", sys.path)
import secrets
print("secrets.__file__:", getattr(secrets, "__file__", "(frozen or built-in)"))
print("password set:", bool(getattr(secrets, "WIFI_PASSWORD", "")))

def size(path):
    try:
        return os.stat(path)[6]
    except OSError:
        return None

for base in sys.path + ["/", "/system", "/lib", "/state"]:
    for name in ("secrets.py", "secrets.mpy"):
        path = (base.rstrip("/") or "") + "/" + name if base else name
        found = size(path)
        if found is not None:
            print("candidate:", path, found, "bytes")
