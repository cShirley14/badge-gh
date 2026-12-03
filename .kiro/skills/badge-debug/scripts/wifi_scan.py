# Low-level Wi-Fi diagnosis: scan, country, raw connect status. Never prints the password.
# Run: timeout 60 mpremote connect PORT run wifi_scan.py
# MicroPython rp2 status codes: 0 idle, 1 connecting, 2 connected no IP,
# 3 got IP, -1 connect fail, -2 no AP found, -3 wrong password.
import time
import network
import secrets

try:
    import rp2
    print("country:", rp2.country())
except Exception as exc:
    print("country unavailable:", repr(exc))

wlan = network.WLAN(network.STA_IF)
wlan.active(True)
print("active:", wlan.active())
target = secrets.WIFI_SSID
print("target SSID:", repr(target), "len", len(target))

seen = False
for attempt in range(2):
    results = wlan.scan()
    print("scan %d: %d networks" % (attempt + 1, len(results)))
    for ssid, bssid, channel, rssi, security, hidden in results:
        name = ssid.decode("utf-8", "replace")
        mark = "  <== TARGET" if name == target else ""
        if name == target:
            seen = True
        print("  ch=%2d rssi=%4d sec=%d %r%s" % (channel, rssi, security, name, mark))
    if seen:
        break
    time.sleep(1)
print("target visible:", seen)

wlan.connect(target, secrets.WIFI_PASSWORD)
start = time.ticks_ms()
last = None
while time.ticks_diff(time.ticks_ms(), start) < 25000:
    status = wlan.status()
    if status != last:
        print("t=%5dms raw status=%d" % (time.ticks_diff(time.ticks_ms(), start), status))
        last = status
    if status == 3 or status < 0:
        break
    time.sleep_ms(100)
print("isconnected:", wlan.isconnected())
if wlan.isconnected():
    print("ifconfig:", wlan.ifconfig())
wlan.disconnect()
