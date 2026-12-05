# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Christopher A. Tankelewicz (ThinkTank4n6)
"""A tiny MQTT 3.1.1 broker for the tests (4.37): CONNECT (with a user check
and the will), SUBSCRIBE with + wildcards, PUBLISH (QoS 0, retained), PING,
DISCONNECT. Not for anything else."""
import socket
import threading

from eaveluxos.homeassistant import packet, publish_packet


def _match(filt, topic):
    f, t = filt.split("/"), topic.split("/")
    if len(f) != len(t) and "#" not in f:
        return False
    for a, b in zip(f, t):
        if a == "#":
            return True
        if a != "+" and a != b:
            return False
    return len(f) == len(t)


class Broker:
    def __init__(self, user=None, password=None):
        self.user, self.password = user, password
        self.srv = socket.socket()
        self.srv.bind(("127.0.0.1", 0))
        self.srv.listen()
        self.port = self.srv.getsockname()[1]
        self.retained = {}
        self.log = []              # (topic, payload, retain) of every publish from a client
        self.clients = []          # [sock, [filters], will]
        self.lock = threading.Lock()
        self.connects = 0
        threading.Thread(target=self._accept, daemon=True).start()

    def close(self):
        self.srv.close()
        for c in list(self.clients):
            try:
                c[0].close()
            except OSError:
                pass

    def _accept(self):
        while True:
            try:
                s, _ = self.srv.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(s,), daemon=True).start()

    def _read(self, s, buf):
        while True:
            if len(buf) >= 2:
                n, m, i = 0, 1, 1
                while i < len(buf):
                    b = buf[i]
                    n += (b & 0x7F) * m
                    m *= 128
                    i += 1
                    if not b & 0x80:
                        break
                else:
                    i = None
                if i is not None and len(buf) >= i + n and not buf[i - 1] & 0x80:
                    return buf[0], buf[i:i + n], buf[i + n:]
            chunk = s.recv(4096)
            if not chunk:
                raise OSError("closed")
            buf += chunk

    def publish(self, topic, payload, retain=False, frm=None):
        data = payload.encode() if isinstance(payload, str) else payload
        with self.lock:
            if retain:
                if data:
                    self.retained[topic] = data
                else:
                    self.retained.pop(topic, None)
            targets = [c for c in self.clients if c is not frm and any(_match(f, topic) for f in c[1])]
        for c in targets:
            try:
                c[0].sendall(publish_packet(topic, data))
            except OSError:
                pass

    def _serve(self, s):
        buf = b""
        me = [s, [], None]
        clean = False
        try:
            kind, body, buf = self._read(s, buf)
            assert kind >> 4 == 1
            flags = body[7]
            j = 10

            def take(j):
                ln = int.from_bytes(body[j:j + 2], "big")
                return body[j + 2:j + 2 + ln], j + 2 + ln
            cid, j = take(j)
            will = None
            if flags & 0x04:
                wt, j = take(j)
                wm, j = take(j)
                will = (wt.decode(), wm, bool(flags & 0x20))
            user = pw = None
            if flags & 0x80:
                user, j = take(j)
                user = user.decode()
            if flags & 0x40:
                pw, j = take(j)
                pw = pw.decode()
            if self.user is not None and (user != self.user or pw != self.password):
                s.sendall(b"\x20\x02\x00\x04")
                s.close()
                return
            s.sendall(b"\x20\x02\x00\x00")
            me[2] = will
            with self.lock:
                self.clients.append(me)
                self.connects += 1
            while True:
                kind, body, buf = self._read(s, buf)
                t = kind >> 4
                if t == 3:
                    tl = int.from_bytes(body[:2], "big")
                    topic, payload = body[2:2 + tl].decode(), body[2 + tl:]
                    self.log.append((topic, payload, bool(kind & 1)))
                    self.publish(topic, payload, bool(kind & 1), frm=me)
                elif t == 8:
                    pid, rest, filts = body[:2], body[2:], []
                    while rest:
                        ln = int.from_bytes(rest[:2], "big")
                        filts.append(rest[2:2 + ln].decode())
                        rest = rest[3 + ln:]
                    me[1] += filts
                    s.sendall(packet(0x90, pid + bytes(len(filts))))
                    with self.lock:
                        ret = [(tp, p) for tp, p in self.retained.items() if any(_match(f, tp) for f in filts)]
                    for tp, p in ret:
                        s.sendall(publish_packet(tp, p, True))
                elif t == 12:
                    s.sendall(b"\xd0\x00")
                elif t == 14:
                    clean = True
                    return
        except (OSError, AssertionError, IndexError):
            pass
        finally:
            with self.lock:
                if me in self.clients:
                    self.clients.remove(me)
            if not clean and me[2]:
                self.publish(me[2][0], me[2][1], me[2][2])
            try:
                s.close()
            except OSError:
                pass
