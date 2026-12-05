"""Standalone: 4.37's MQTT client sent keep-alive pings but never checked
that the broker answered. On a connection that died silently (a Wi-Fi drop:
writes still "work"), it stayed "connected" while Home Assistant showed
EaveLuxOS unavailable. Run: python3 tests/repro_min_mqtt_halfopen.py [--fixed]"""
import sys
FIXED, KEEPALIVE = "--fixed" in sys.argv, 30
class DeadLink:                        # writes are accepted; nothing ever comes back
    def send(self, data): pass
    def recv(self): return None
link, last_out, last_in, connected = DeadLink(), 0.0, 0.0, True
for now in range(0, 600, 1):           # ten minutes of the loop, one second a turn
    if link.recv() is not None: last_in = now
    if now - last_out >= KEEPALIVE * 0.8: link.send(b"\xc0\x00"); last_out = now   # PINGREQ
    if FIXED and now - last_in > KEEPALIVE * 1.5:        # no answer, not even to a ping
        connected = False; break
if connected:
    print("BUG: still 'connected' after 10 minutes of silence; Home Assistant shows it unavailable")
    sys.exit(1)
print(f"OK: the dead connection was noticed after {now} s and is made again")
