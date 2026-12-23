"""Small client for the OpenRGB SDK server (standard library only)."""
import socket, struct, threading

COUNT, DATA, VERSION, NAME, LIST_UPDATED, RESCAN = 0, 1, 40, 50, 100, 140
UPDATE_LEDS, CUSTOM_MODE, UPDATE_MODE = 1050, 1100, 1101
KINDS = ["motherboard", "ram", "gpu", "cooler", "strip", "keyboard", "mouse", "mousemat",
         "headset", "headset stand", "gamepad", "light", "speaker", "virtual", "storage",
         "case", "microphone", "accessory", "keypad"]


class Reader:
    def __init__(self, b):
        self.b, self.p = b, 0

    def n(self, fmt):
        v = struct.unpack_from("<" + fmt, self.b, self.p)
        self.p += struct.calcsize("<" + fmt)
        return v[0] if len(v) == 1 else v

    def s(self):
        n = self.n("H")
        v = self.b[self.p:self.p + n]
        self.p += n
        return v.rstrip(b"\0").decode("utf-8", "replace")


def parse_controller(raw, ver):
    r = Reader(raw)
    r.n("I")
    kind = r.n("i")
    d = {"kind": KINDS[kind] if 0 <= kind < len(KINDS) else "other", "name": r.s()}
    for _ in range(5 if ver >= 1 else 4):
        r.s()
    modes = r.n("H")
    r.n("i")
    d["modes"] = []
    for _ in range(modes):
        start = r.p
        m = {"name": r.s()}
        r.n("iIII")
        top = r.n("II")[1] if ver >= 3 else 0
        r.n("III")
        bright = r.p - start
        if ver >= 3:
            r.n("I")
        m["color_mode"] = r.n("II")[1]
        n = r.n("H")
        r.p += 4 * n
        m["raw"] = bytearray(raw[start:r.p])
        if ver >= 3 and top:           # full brightness; Contour does its own dimming
            struct.pack_into("<I", m["raw"], bright, top)
        d["modes"].append(m)
    zones = []
    for _ in range(r.n("H")):
        z = {"name": r.s()}
        _t, _mn, _mx, z["count"] = r.n("iIII")
        size = r.n("H")
        if size:                       # size of the matrix block, in bytes
            r.p += size
        if ver >= 4:
            for _ in range(r.n("H")):
                r.s()
                r.n("iII")
        if ver >= 5:
            r.n("I")
        zones.append(z)
    d["zones"] = zones
    d["leds"] = []
    for _ in range(r.n("H")):
        d["leds"].append(r.s())
        r.n("I")
    n = r.n("H")
    d["colors"] = [tuple(raw[r.p + i * 4:r.p + i * 4 + 3]) for i in range(n)]
    r.p += 4 * n
    d["parsed"] = r.p
    return d


class OpenRGB:
    MAX_VER = 4

    def __init__(self, host="127.0.0.1", port=6742):
        self.addr = (host, port)
        self.sock = None
        self.lock = threading.Lock()
        self.changed = False
        self.ver = self.server_ver = 0

    def connect(self):
        s = socket.create_connection(self.addr, timeout=2)
        s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        s.settimeout(8)
        self.sock = s
        try:
            self._send(0, VERSION, struct.pack("<I", self.MAX_VER))
            self.server_ver = struct.unpack("<I", self._wait(VERSION))[0]
            self.ver = min(self.MAX_VER, self.server_ver)
            self._send(0, NAME, b"Contour\0")
        except Exception:
            self.close()
            raise

    def close(self):
        if self.sock:
            try:
                self.sock.close()
            finally:
                self.sock = None

    def _send(self, dev, pid, body=b""):
        if not self.sock:
            raise ConnectionError("not connected")
        with self.lock:
            self.sock.sendall(b"ORGB" + struct.pack("<III", dev, pid, len(body)) + body)

    def _exact(self, n):
        out = b""
        while len(out) < n:
            c = self.sock.recv(n - len(out))
            if not c:
                raise ConnectionError("OpenRGB closed the connection")
            out += c
        return out

    def _packet(self):
        h = self._exact(16)
        if h[:4] != b"ORGB":
            raise ConnectionError("not an OpenRGB server")
        _dev, pid, size = struct.unpack("<III", h[4:])
        return pid, self._exact(size)

    def _wait(self, want):
        while True:
            pid, body = self._packet()
            if pid == LIST_UPDATED:
                self.changed = True
            if pid == want:
                return body

    def poll(self):
        """Read any 'device list changed' notices without blocking."""
        import select
        while self.sock and select.select([self.sock], [], [], 0)[0]:
            pid, _ = self._packet()
            if pid == LIST_UPDATED:
                self.changed = True

    def devices(self):
        self.changed = False
        self._send(0, COUNT)
        n = struct.unpack_from("<I", self._wait(COUNT))[0]
        out = []
        for i in range(n):
            self._send(i, DATA, struct.pack("<I", self.ver))
            d = parse_controller(self._wait(DATA), self.ver)
            d["id"] = i
            out.append(d)
        return out

    def take_control(self, dev):
        """Switch a device to its live mode, the way OpenRGB's own window does.

        CUSTOM_MODE alone only marks the mode as chosen on versions before 1.0; mice and
        graphics cards ignore colours until the full mode is sent.
        """
        for want in ("Direct", "Custom", "Static"):
            for i, m in enumerate(dev["modes"]):
                if m["name"] == want and m["color_mode"] in (1, 2):
                    body = struct.pack("<i", i) + bytes(m["raw"])
                    self._send(dev["id"], UPDATE_MODE, struct.pack("<I", len(body) + 4) + body)
                    return
        self._send(dev["id"], CUSTOM_MODE)

    def set_leds(self, dev, colors):
        body = struct.pack("<H", len(colors)) + b"".join(bytes(c) + b"\0" for c in colors)
        self._send(dev, UPDATE_LEDS, struct.pack("<I", len(body) + 4) + body)

    def rescan(self):
        if self.server_ver >= 5:
            self._send(0, RESCAN)
