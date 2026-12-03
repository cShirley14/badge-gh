# NTP diagnosis: DNS, then up to 4 settime attempts with a longer timeout.
# Run: timeout 60 mpremote connect PORT run ntp_probe.py
import socket
import time
import ntptime
import wifi

wifi.connect(timeout=15, retries=2)
start = time.ticks_ms()
while not wifi.connect() and time.ticks_diff(time.ticks_ms(), start) < 20000:
    time.sleep_ms(200)
print("wifi:", wifi.status())
print("ntptime host:", ntptime.host, "default timeout:", ntptime.timeout)
try:
    print("dns:", socket.getaddrinfo(ntptime.host, 123)[0][-1])
except Exception as exc:
    print("dns failed:", repr(exc))
ntptime.timeout = 3
for attempt in range(1, 5):
    began = time.ticks_ms()
    try:
        ntptime.settime()
        print("attempt %d OK after %d ms, clock: %s" % (
            attempt, time.ticks_diff(time.ticks_ms(), began), time.gmtime()))
        break
    except Exception as exc:
        print("attempt %d failed after %d ms: %r" % (
            attempt, time.ticks_diff(time.ticks_ms(), began), exc))
        time.sleep_ms(1000)
wifi.disconnect()
