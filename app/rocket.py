"""Reads Rocket League's official Stats API and turns a match into light."""
import codecs, json, math, os, re, shutil, socket, threading, time

PORT = 49123
SECTION = "[TAGame.MatchStatsExporter_TA]"


class Frames:
    """The game streams JSON objects back to back; split them safely."""
    def __init__(self):
        self.buf = ""
        self.dec = codecs.getincrementaldecoder("utf-8")("replace")
        self.json = json.JSONDecoder()

    def feed(self, chunk):
        self.buf += self.dec.decode(chunk)
        out = []
        while True:
            start = self.buf.find("{")
            if start < 0:
                self.buf = ""
                break
            try:
                obj, end = self.json.raw_decode(self.buf, start)
            except ValueError:
                self.buf = self.buf[start:]
                if len(self.buf) > 2_000_000:
                    self.buf = ""
                break
            self.buf = self.buf[end:]
            data = obj.get("Data", {})
            if isinstance(data, str):          # the game has sent Data both ways
                try:
                    data = json.loads(data) if data else {}
                except ValueError:
                    data = {}
            out.append((obj.get("Event", ""), data if isinstance(data, dict) else {}))
        return out


def hexrgb(h, default):
    m = re.fullmatch(r"#?([0-9a-fA-F]{6})", str(h or ""))
    return tuple(int(m[1][i:i + 2], 16) for i in (0, 2, 4)) if m else default


BLUE, ORANGE = (0, 90, 255), (255, 95, 0)


class Match:
    def __init__(self):
        self.lock = threading.Lock()
        self.me = ""
        self.reset()

    def reset(self):
        self.live = False
        self.team = None
        self.score = [0, 0]
        self.colors = [BLUE, ORANGE]
        self.clock, self.length, self.overtime = 300, 300, False
        self.boost = None
        self.fx = []
        self.last = 0
        self.note = ""
        self.names = []

    def add(self, kind, color, secs, note=""):
        self.fx = [f for f in self.fx if time.monotonic() - f["t"] < f["d"]][-3:]
        self.fx.append({"k": kind, "c": color, "t": time.monotonic(), "d": secs})
        if note:
            self.note = note

    def is_me(self, ref):
        return bool(self.me) and str((ref or {}).get("Name", "")).lower() == self.me.lower()

    def handle(self, ev, d):
        with self.lock:
            self.last = time.monotonic()
            if ev == "MatchDestroyed":
                self.reset()
                return
            if ev in ("MatchCreated", "MatchInitialized"):
                self.reset()
                self.last = time.monotonic()
            self.live = True
            getattr(self, "on_" + ev, lambda d: None)(d)

    def on_UpdateState(self, d):
        g = d.get("Game") or {}
        for t in g.get("Teams") or []:
            i = t.get("TeamNum")
            if i in (0, 1):
                self.score[i] = int(t.get("Score") or 0)
                self.colors[i] = self.vivid(hexrgb(t.get("ColorPrimary"), (BLUE, ORANGE)[i]))
        self.names = [str(p.get("Name", "")) for p in d.get("Players") or []]
        target = (g.get("Target") or {}).get("Name")
        self.team = self.boost = None
        for p in d.get("Players") or []:
            if self.is_me(p):
                self.team = p.get("TeamNum") if p.get("TeamNum") in (0, 1) else None
            if p.get("Boost") is not None and (self.is_me(p) or p.get("Name") == target):
                self.boost = max(0, min(100, p["Boost"]))
        if "TimeSeconds" in g:
            self.on_ClockUpdatedSeconds({"TimeSeconds": g["TimeSeconds"], "bOvertime": g.get("bOvertime")})

    @staticmethod
    def vivid(c):
        # team colours are made for a screen; stretch them so LEDs do not look washed out
        lo, hi = min(c), max(c)
        if hi - lo < 12:
            return c
        return tuple(round(255 * ((v - lo * .85) / (hi - lo * .85))) for v in c)

    def on_ClockUpdatedSeconds(self, d):
        self.clock = max(0, int(d.get("TimeSeconds") or 0))
        self.overtime = bool(d.get("bOvertime"))
        if not self.overtime:
            self.length = max(self.length, self.clock)

    def on_CountdownBegin(self, d):
        self.add("count", (255, 255, 255), 3, "Kickoff")

    def on_GoalScored(self, d):
        s = d.get("Scorer") or {}
        team = s.get("TeamNum")
        c = self.colors[team] if team in (0, 1) else (255, 255, 255)
        mine = self.is_me(s)
        self.add("mygoal" if mine else "goal", c, 4.2 if mine else 2.8,
                 "Your goal" if mine else f"Goal by {s.get('Name', 'someone')}")

    def on_StatfeedEvent(self, d):
        ev = str(d.get("EventName", "")).lower()
        who, hit = d.get("MainTarget"), d.get("SecondaryTarget")
        if "save" in ev and (self.is_me(who) or not self.me):
            self.add("sweep", (0, 255, 170), 1.3, "Epic save" if "epic" in ev else "Save")
        elif "demo" in ev and "demolition" not in ev:
            if self.is_me(hit):
                self.add("dark", (255, 0, 0), 1.8, "You got demolished")
            elif self.is_me(who) or not self.me:
                self.add("burst", (255, 30, 0), 1.2, "Demolition")

    def on_CrossbarHit(self, d):
        self.add("ring", (255, 255, 255), .9, "Off the crossbar")

    def on_MatchEnded(self, d):
        w = d.get("WinnerTeamNum")
        if w in (0, 1):
            lost = self.team is not None and self.team != w
            self.add("dark" if lost else "win", self.colors[w], 3 if lost else 8, "Match lost" if lost else "Match won"
                     if self.team is not None else "Match over")

    # ---- painting -------------------------------------------------------
    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            if self.live and now - self.last > 12:
                self.reset()
            return {"live": self.live, "team": self.team, "score": list(self.score), "colors": list(self.colors),
                    "clock": self.clock, "length": self.length, "overtime": self.overtime, "boost": self.boost,
                    "note": self.note, "names": list(self.names), "fx": [dict(f) for f in self.fx if now - f["t"] < f["d"]]}


def mix(a, b, k):
    k = 0 if k < 0 else 1 if k > 1 else k
    return tuple(a[i] + (b[i] - a[i]) * k for i in range(3))


FROW = ["Key: F%d" % i for i in range(1, 13)]
NUMS = ["Key: " + c for c in "1234567890-="]
LETTERS = ["Key: " + c for c in "QWERTYUIOP[]"]


def paint(m, dev, pts, t, now):
    """Colours for one device during a match."""
    if m["team"] is None:
        base = [mix(m["colors"][0], m["colors"][1], (x - 10.2) / 2 + .5) for x, _ in pts]
    else:
        base = [m["colors"][m["team"]]] * len(pts)
    urgent = m["overtime"] or (0 < m["clock"] <= 10)
    out = []
    for (x, y), c in zip(pts, base):
        w = .26 + .12 * math.sin(x * .35 - t * 1.4 + y * .5)
        if urgent:
            w = .22 + .3 * (.5 + .5 * math.sin(t * 5))     # under one pulse a second
        out.append(mix((0, 0, 0), c, w))
    if dev["kind"] == "keyboard":
        at = {n: i for i, n in enumerate(dev["leds"])}
        def bar(keys, amount, col):
            for i, k in enumerate(keys):
                if k in at:
                    out[at[k]] = mix((0, 0, 0), col, max(.03, min(1, amount * len(keys) - i)))
        if m["overtime"]:
            bar(FROW, 1, (255, 170, 0))
        else:
            left = m["clock"] / max(1, m["length"])
            bar(FROW, left, (255, 40, 0) if m["clock"] <= 30 else (255, 255, 255))
        for k in NUMS:
            if k in at:
                out[at[k]] = (0, 0, 0)
        for side in (0, 1):
            keys = NUMS[:6] if side == 0 else NUMS[::-1][:6]
            for k in keys[:min(6, m["score"][side])]:
                if k in at:
                    out[at[k]] = m["colors"][side]
        if m["boost"] is not None:
            bar(LETTERS, m["boost"] / 100, (255, 150, 0))
    for f in m["fx"]:
        a = now - f["t"]
        k = a / f["d"]
        fade = (1 - k) ** 1.4
        for i, (x, y) in enumerate(pts):
            r = math.hypot(x - 10.5, (y - 2.6) * 1.5)
            kind = f["k"]
            if kind in ("goal", "mygoal"):
                if kind == "mygoal":
                    p = (a * 15) % 21                       # fresh ring about every 1.4 s
                else:
                    p = a * 17
                ring = math.exp(-((r - p) / 2.3) ** 2)
                fill = fade if r < a * 17 else 0
                out[i] = mix(mix(out[i], f["c"], fill), (255, 255, 255), ring * min(1, fade * 1.5) * .9)
            elif kind == "win":
                v = .5 + .5 * math.sin(x * .55 - a * 4 + y * .4)
                out[i] = mix(out[i], mix(f["c"], (255, 215, 120), v ** 3), min(1, (1 - k) * 4) * (.35 + .65 * v))
            elif kind == "sweep":
                out[i] = mix(out[i], f["c"], math.exp(-((x + y * .6 - (a * 32 - 8)) / 4) ** 2))
            elif kind == "burst":
                out[i] = mix(out[i], f["c"], math.exp(-((r - a * 22) / 4) ** 2) + fade * .4)
            elif kind == "ring":
                out[i] = mix(out[i], f["c"], math.exp(-((r - a * 30) / 1.8) ** 2) * fade)
            elif kind == "dark":
                out[i] = mix(out[i], mix((0, 0, 0), f["c"], .22 * fade), min(1, (1 - k) * 2))
            elif kind == "count":
                out[i] = mix(out[i], f["c"], max(0, 1 - (a % 1) * 2.4) * .7)
    return out


class Feed(threading.Thread):
    def __init__(self, match):
        super().__init__(daemon=True)
        self.match, self.connected, self.enabled = match, False, True

    def run(self):
        while True:
            if not self.enabled:
                time.sleep(1)
                continue
            try:
                with socket.create_connection(("127.0.0.1", PORT), timeout=2) as s:
                    s.settimeout(1)
                    fr = Frames()
                    self.connected = True
                    while self.enabled:
                        try:
                            c = s.recv(65536)
                        except socket.timeout:
                            continue
                        if not c:
                            break
                        for ev, d in fr.feed(c):
                            try:
                                self.match.handle(ev, d)
                            except Exception as e:
                                print("skipped", ev, repr(e))
            except OSError:
                pass
            self.connected = False
            time.sleep(2)


# ---- finding the game and switching its feed on -------------------------
def find_game():
    spots = []
    root = os.path.join(os.environ.get("ProgramData", r"C:\ProgramData"), "Epic", "EpicGamesLauncher", "Data", "Manifests")
    try:
        for f in os.listdir(root):
            if f.endswith(".item"):
                with open(os.path.join(root, f), encoding="utf-8", errors="replace") as h:
                    j = json.load(h)
                if "rocket league" in str(j.get("DisplayName", "")).lower():
                    spots.append(j.get("InstallLocation", ""))
    except (OSError, ValueError):
        pass
    steam = os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Steam")
    libs = [steam]
    try:
        with open(os.path.join(steam, "steamapps", "libraryfolders.vdf"), encoding="utf-8", errors="replace") as h:
            libs += [p.replace("\\\\", "\\") for p in re.findall(r'"path"\s+"([^"]+)"', h.read())]
    except OSError:
        pass
    spots += [os.path.join(l, "steamapps", "common", "rocketleague") for l in libs]
    for s in spots:
        if s and os.path.isdir(os.path.join(s, "TAGame")):
            return s
    return None


def ini_path(game):
    cfg = os.path.join(game, "TAGame", "Config")
    a, b = os.path.join(cfg, "TAStatsAPI.ini"), os.path.join(cfg, "DefaultStatsAPI.ini")
    return b if os.path.exists(b) and not os.path.exists(a) else a


def feed_on(game):
    try:
        with open(ini_path(game), encoding="utf-8-sig", errors="replace") as h:
            m = re.search(r"^\s*PacketSendRate\s*=\s*([\d.]+)", h.read(), re.M | re.I)
        return bool(m and float(m[1]) > 0)
    except (OSError, ValueError):
        return False


def turn_on(game, rate=20):
    """Set the documented PacketSendRate switch. Keeps a backup of the original file."""
    p = ini_path(game)
    text = ""
    if os.path.exists(p):
        with open(p, encoding="utf-8-sig", errors="replace") as h:
            text = h.read()
        if not os.path.exists(p + ".contour-backup"):
            shutil.copy2(p, p + ".contour-backup")
    if SECTION.lower() not in text.lower():
        text = (text.rstrip() + "\n\n" if text.strip() else "") + f"{SECTION}\nPort={PORT}\nPacketSendRate={rate}\n"
    elif re.search(r"^\s*PacketSendRate\s*=", text, re.M | re.I):
        text = re.sub(r"^\s*PacketSendRate\s*=.*$", f"PacketSendRate={rate}", text, flags=re.M | re.I)
    else:
        i = text.lower().index(SECTION.lower()) + len(SECTION)
        text = text[:i] + f"\nPacketSendRate={rate}" + text[i:]
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as h:
        h.write(text)
    return p


def demo(match):
    """A short pretend match, so you can see the lights without queueing."""
    me = match.me or "You"
    old = match.me
    match.me = me
    a = {"Name": me, "Shortcut": 1, "TeamNum": 0}
    b = {"Name": "Rival", "Shortcut": 2, "TeamNum": 1}
    sc, clock = [0, 0], 48
    def state(ot=False):
        match.handle("UpdateState", {"Players": [a, b], "Game": {"Teams": [
            {"TeamNum": 0, "Score": sc[0], "ColorPrimary": "1873FF"}, {"TeamNum": 1, "Score": sc[1], "ColorPrimary": "FF7A1A"}],
            "TimeSeconds": clock, "bOvertime": ot}})
    script = {0: ("CountdownBegin", {}), 5: ("StatfeedEvent", {"EventName": "Save", "MainTarget": a}),
              8: ("GoalScored", {"Scorer": a}), 14: ("CrossbarHit", {}), 17: ("StatfeedEvent", {"EventName": "Demolish", "MainTarget": a, "SecondaryTarget": b}),
              20: ("GoalScored", {"Scorer": b}), 25: ("GoalScored", {"Scorer": a}), 31: ("MatchEnded", {"WinnerTeamNum": 0})}
    try:
        match.handle("MatchInitialized", {})
        for s in range(40):
            clock = max(0, 48 - s * 2 if s < 31 else 0)
            ev = script.get(s)
            if ev and ev[0] == "GoalScored":
                sc[ev[1]["Scorer"]["TeamNum"]] += 1
            state()
            if ev:
                match.handle(*ev)
            time.sleep(1)
    finally:
        match.handle("MatchDestroyed", {})
        match.me = old
