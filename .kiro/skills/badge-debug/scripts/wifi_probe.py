# Wi-Fi join + NTP test using the same calls as nixos_lifelog's publish flow.
# Run: timeout 45 mpremote connect PORT run wifi_probe.py
# Status codes from the app: -2 network not found (wrong name or 5 GHz), -3 wrong password.
# Side effect: sets the badge RTC via NTP if Wi-Fi joins (harmless).
import time
import wifi

LIMIT_MS = 20000
wifi.connect(timeout=15, retries=2)
start = time.ticks_ms()
last = None
ok = False
while time.ticks_diff(time.ticks_ms(), start) < LIMIT_MS:
    if wifi.connect():
        ok = True
        break
    status = wifi.status()
    if status != last:
        print("t=%ds status=%r" % (time.ticks_diff(time.ticks_ms(), start) // 1000, status))
        last = status
    time.sleep_ms(200)
print("connected:", ok, "status:", wifi.status())
if ok:
    print("ip:", wifi.ip(), "gateway:", wifi.gateway())
    import ntptime
    print("clock before:", time.gmtime())
    try:
        ntptime.settime()
        print("clock after:", time.gmtime())
    except Exception as exc:
        print("ntp failed:", repr(exc))
wifi.disconnect()
