"""Contour: one place for the lights on your desk. Runs only on this PC."""
import json, os, queue, subprocess, sys, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import effects, layout, rocket, updater
from orgb import OpenRGB

PORT = int(os.environ.get("CONTOUR_PORT", 8777))
URL = f"http://127.0.0.1:{PORT}/"
STORE = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~/.config"), "Contour")
FILE = os.path.join(STORE, "settings.json")
EFFECTS = ["contour", "wave", "breathe", "rain", "spectrum", "solid"]
DEFAULT = {"on": True, "effect": "contour", "a": "#ff5a1f", "b": "#0094ff", "speed": 50, "brightness": 100,
           "off": [], "seen": [], "rocket": True, "me": ""}


class App:
    def __init__(self):
        self.s = dict(DEFAULT)
        try:
            with open(FILE, encoding="utf-8") as h:
                self.s.update({k: v for k, v in json.load(h).items() if k in DEFAULT})
        except (OSError, ValueError):
            pass
        self.rgb, self.devs, self.frame = OpenRGB(), [], {}
        self.status = "starting"
        self.match = rocket.Match()
        self.match.me = self.s["me"]
        self.feed = rocket.Feed(self.match)
        self.demo = None
        self.t = 0.0
        self.taken = set()          # devices already switched to live mode
        self.launched = self.rescanned = False
        self.watch, self.wlock = set(), threading.Lock()
        self.game, self.game_on, self.restart_game = None, False, False
        self.failed = ""
        self.update, self.updating, self.said = None, False, ""
        self.stop = False

    def save(self):
        os.makedirs(STORE, exist_ok=True)
        tmp = FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as h:
            json.dump(self.s, h, indent=1)
        os.replace(tmp, FILE)

    def patch(self, p):
        for k, v in p.items():
            if k in ("a", "b") and isinstance(v, str) and len(v) == 7 and v[0] == "#":
                int(v[1:], 16)
                self.s[k] = v.lower()
            elif k == "effect" and v in EFFECTS:
                self.s[k] = v
            elif k in ("speed", "brightness"):
                self.s[k] = max(0, min(100, int(v)))
            elif k in ("on", "rocket"):
                self.s[k] = bool(v)
            elif k == "me":
                self.s[k] = str(v).strip()[:64]
                if not self.demo_live():
                    self.match.me = self.s[k]
            elif k == "off" and isinstance(v, list):
                self.s[k] = [str(x) for x in v][:50]
        self.save()
        self.push("state", self.state())

    def demo_live(self):
        return bool(self.demo and self.demo.is_alive())

    def state(self):
        return {**{k: self.s[k] for k in DEFAULT if k != "seen"}, "status": self.status,
                "devices": [{"id": d["id"], "name": d["name"], "kind": d["kind"], "leds": d["leds"],
                             "keys": [layout.KEYS.get(n) for n in d["leds"]] if d["kind"] == "keyboard" else None}
                            for d in self.devs],
                "version": updater.VERSION, "update": self.update and {k: self.update[k] for k in ("version", "notes")},
                "updating": self.updating, "said": self.said,
                "game": {"found": bool(self.game), "on": self.game_on, "restart": self.restart_game,
                         "connected": self.feed.connected, "demo": self.demo_live()}}

    # ---- live updates to the window
    def push(self, kind, data):
        msg = f"event: {kind}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n".encode()
        with self.wlock:
            for q in list(self.watch):
                try:
                    q.put_nowait(msg)
                except queue.Full:
                    pass

    # ---- OpenRGB
    def start_openrgb(self):
        if self.launched or os.name != "nt":
            return
        self.launched = True
        for root in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)")):
            exe = os.path.join(root or "", "OpenRGB", "OpenRGB.exe")
            if os.path.isfile(exe):
                subprocess.Popen([exe, "--server", "--startminimized"], cwd=os.path.dirname(exe))
                return

    def load(self):
        devs = self.rgb.devices()
        for d in devs:
            d["pts"], d["sent"], d["next"], d["at"] = layout.place(d), None, 0, 0
            if d["leds"] and d["name"] not in self.taken:
                self.rgb.take_control(d)
                self.taken.add(d["name"])
        self.devs = devs
        names = [d["name"] for d in devs]
        if devs and not self.rescanned and set(self.s["seen"]) - set(names):
            self.rescanned = True           # something we have seen before is missing: look once more
            self.rgb.rescan()
        if set(names) - set(self.s["seen"]):
            self.s["seen"] = sorted(set(self.s["seen"]) | set(names))
            self.save()
        self.push("state", self.state())

    def link(self):
        """Keep the connection to OpenRGB alive and feed it frames."""
        while not self.stop:
            try:
                self.rgb.connect()
                self.taken = set()
                self.load()
                self.status = "ready"
                self.push("state", self.state())
                self.run()
            except Exception as e:
                if not isinstance(e, OSError):
                    print("lights:", repr(e))
                self.rgb.close()
                self.devs = []
                if self.status != "waiting":
                    self.status = "waiting"
                    self.push("state", self.state())
                self.start_openrgb()
                time.sleep(2)

    def run(self):
        last, checked, shown = time.monotonic(), 0, 0
        was_live = None
        while not self.stop:
            now = time.monotonic()
            self.t += (now - last) * (.15 + self.s["speed"] / 50)
            last = now
            if now - checked > 1:
                checked = now
                self.rgb.poll()
                if self.rgb.changed:
                    time.sleep(.6)
                    self.load()
            m = self.match.snapshot()
            live = m["live"] and (self.s["rocket"] or self.demo_live())
            if (live, self.feed.connected, self.demo_live()) != was_live:
                was_live = (live, self.feed.connected, self.demo_live())
                self.push("state", self.state())
            a, b = effects.hexc(self.s["a"]), effects.hexc(self.s["b"])
            gain = (self.s["brightness"] / 100) ** 1.6 if self.s["on"] else 0
            view = {}
            for d in self.devs:
                if d["name"] in self.s["off"] or gain == 0:
                    px = [(0, 0, 0)] * len(d["pts"])
                else:
                    if live:
                        px = rocket.paint(m, d, d["pts"], now, now)
                    else:
                        px = [effects.color(self.s["effect"], x, y, self.t, a, b) for x, y in d["pts"]]
                    px = [tuple(max(0, min(255, int(v * gain + .5))) for v in c) for c in px]
                view[d["id"]] = px
                # repeat a still picture now and then: OpenRGB can drop the last frame of a change
                if px and now >= d["next"] and (px != d["sent"] or now - d["at"] > 1.5):
                    self.rgb.set_leds(d["id"], px)
                    d["sent"], d["at"] = px, now
                    # keyboards and mice are quick; everything else gets a gentler pace
                    d["next"] = now + {"keyboard": .03, "mouse": .05}.get(d["kind"], .12)
            if self.watch and now - shown > .06:
                shown = now
                self.push("frame", {"p": {k: "".join("%02x%02x%02x" % c for c in v) for k, v in view.items()},
                                    "m": {k: m[k] for k in ("score", "clock", "overtime", "note", "team", "boost", "names")} if live else None})
            time.sleep(max(.002, .033 - (time.monotonic() - now)))

    def look_for_game(self):
        self.game = rocket.find_game()
        self.game_on = bool(self.game and rocket.feed_on(self.game))

    def look_for_update(self, asked=False):
        try:
            self.update = updater.check()
            if self.update and self.update["version"] == self.failed and not asked:
                self.update = None
            if asked:
                self.said = "" if self.update else "You have the latest version."
            return ""
        except updater.Problem as e:
            return str(e) if asked else ""
        finally:
            self.push("state", self.state())

    def keep_looking(self):
        while not self.stop:
            self.look_for_update()
            time.sleep(6 * 3600)

    def install_update(self):
        if not self.update or self.updating:
            return ""
        self.updating = True
        self.push("state", self.state())
        try:
            updater.install(self.update)
        except updater.Problem as e:
            self.updating = False
            self.push("state", self.state())
            return str(e)
        threading.Timer(.7, leave, kwargs={"code": 42}).start()      # the launcher starts the new version
        return ""

    def act(self, what):
        if what == "check":
            return self.look_for_update(asked=True)
        if what == "update":
            return self.install_update()
        if what == "demo" and not self.demo_live():
            self.demo = threading.Thread(target=rocket.demo, args=(self.match,), daemon=True)
            self.demo.start()
        elif what == "rescan":
            self.taken = set()
            self.rgb.rescan()
            self.rgb.changed = True
        elif what == "enable-game":
            self.look_for_game()
            if not self.game:
                return "Rocket League wasn't found on this PC."
            try:
                rocket.turn_on(self.game)
            except PermissionError:
                return "Windows blocked the change to Rocket League's settings file. Nothing was changed."
            except OSError as e:
                return f"The settings file couldn't be changed: {e.strerror}"
            self.look_for_game()
            self.restart_game = not self.feed.connected
        elif what == "quit":
            threading.Thread(target=leave, daemon=True).start()
        self.push("state", self.state())
        return ""


app = App()


class Web(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    TYPES = {".html": "text/html; charset=utf-8", ".woff2": "font/woff2", ".js": "text/javascript", ".png": "image/png", ".ico": "image/x-icon"}

    def log_message(self, *a):
        pass

    def ok_host(self):
        return self.headers.get("Host") in (f"127.0.0.1:{PORT}", f"localhost:{PORT}")

    def reply(self, code, body=b"", kind="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.ok_host():
            return self.reply(403)
        path = self.path.split("?")[0]
        if path == "/live":
            q = queue.Queue(12)
            q.put(f"event: state\ndata: {json.dumps(app.state())}\n\n".encode())
            with app.wlock:
                app.watch.add(q)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Connection", "close")
                self.end_headers()
                while not app.stop:
                    try:
                        self.wfile.write(q.get(timeout=5))
                    except queue.Empty:
                        self.wfile.write(b": hi\n\n")
                    self.wfile.flush()
            except OSError:
                pass
            finally:
                with app.wlock:
                    app.watch.discard(q)
                self.close_connection = True
            return
        name = {"/": "index.html"}.get(path, path.lstrip("/"))
        full = os.path.join(HERE, "web", os.path.basename(name))
        if not os.path.isfile(full):
            return self.reply(404)
        with open(full, "rb") as h:
            self.reply(200, h.read(), self.TYPES.get(os.path.splitext(full)[1], "text/plain"))

    def do_POST(self):
        # only this app's own window may change anything
        if not self.ok_host() or self.headers.get("Origin") not in (URL[:-1], f"http://localhost:{PORT}") \
                or "application/json" not in self.headers.get("Content-Type", ""):
            self.close_connection = True
            return self.reply(403)
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 20000:
                raise ValueError
            p = json.loads(self.rfile.read(n) or b"{}")
            err = app.act(str(p.get("do"))) if self.path == "/do" else app.patch(p) or ""
        except (ValueError, TypeError, AttributeError):
            return self.reply(400)
        except OSError as e:
            err = str(e)
        self.reply(200, json.dumps({"error": err}).encode())


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != "nt"      # on Windows this would let two copies share the port


def open_window(*_):
    if os.name == "nt":
        for root in ("ProgramFiles(x86)", "ProgramFiles"):
            exe = os.path.join(os.environ.get(root, ""), "Microsoft", "Edge", "Application", "msedge.exe")
            if os.path.isfile(exe):
                subprocess.Popen([exe, "--app=" + URL, "--window-size=1240,860"])
                return
    webbrowser.open(URL)


tray = None


def leave(*_, code=0):
    app.stop = True
    time.sleep(.3)
    if tray:
        tray.stop()
    os._exit(code)


def main():
    global tray
    for tries in range(20, 0, -1):
        try:
            srv = Server(("127.0.0.1", PORT), Web)
            break
        except OSError:
            if "--restarted" not in sys.argv:
                open_window()       # already running: just show it
                return
            if tries == 1:
                sys.exit(1)
            time.sleep(.5)          # the old version is still closing
    app.look_for_game()
    app.feed.start()
    threading.Thread(target=app.link, daemon=True).start()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    failed = updater.confirm()
    if failed:
        app.failed = failed
        app.said = f"Version {failed} didn't start, so Contour went back to {updater.VERSION}."
    threading.Thread(target=app.keep_looking, daemon=True).start()
    if "--quiet" not in sys.argv:
        open_window()
    try:
        import pystray
        from PIL import Image
    except ImportError:
        pystray = None
    if pystray:
        def fx(name):
            return pystray.MenuItem(name.capitalize(), lambda *_: app.patch({"effect": name, "on": True}),
                                    checked=lambda _i: app.s["effect"] == name, radio=True)
        tray = pystray.Icon("Contour", Image.open(os.path.join(HERE, "web", "icon.png")), "Contour", pystray.Menu(
            pystray.MenuItem("Open Contour", open_window, default=True),
            pystray.MenuItem("Lights on", lambda *_: app.patch({"on": not app.s["on"]}), checked=lambda _i: app.s["on"]),
            pystray.MenuItem("Effect", pystray.Menu(*[fx(e) for e in EFFECTS])),
            pystray.MenuItem("React to Rocket League", lambda *_: app.patch({"rocket": not app.s["rocket"]}), checked=lambda _i: app.s["rocket"]),
            pystray.Menu.SEPARATOR,
            pystray.MenuItem("Quit", leave)))
        tray.run()
    else:
        while True:
            time.sleep(3600)


if __name__ == "__main__":
    if sys.stdout is None or sys.stderr is None:        # started without a console
        os.makedirs(STORE, exist_ok=True)
        sys.stdout = sys.stderr = open(os.path.join(STORE, "log.txt"), "w", encoding="utf-8", buffering=1)
    main()
