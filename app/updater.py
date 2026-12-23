"""Finds, checks and installs new versions of Contour from its GitHub page."""
import hashlib, io, json, os, re, shutil, subprocess, sys, urllib.error, urllib.request, zipfile

BASE = "https://raw.githubusercontent.com/Crazyshermy/Contour/main/"
HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.dirname(os.path.dirname(HERE))           # ...\Contour, when installed
INSTALLED = os.path.basename(os.path.dirname(HERE)) == "versions" and os.path.isfile(os.path.join(HOME, "state.json"))
LIMIT = 30_000_000
KINDS = (".py", ".html", ".js", ".css", ".json", ".txt", ".png", ".ico", ".woff2", ".svg")

with open(os.path.join(HERE, "version.json"), encoding="utf-8") as h:
    VERSION = json.load(h)["version"]


class Problem(Exception):
    pass


def num(v):
    return tuple(int(x) for x in v.split("."))


def get(name, limit):
    req = urllib.request.Request(BASE + name, headers={"User-Agent": "Contour/" + VERSION, "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=20) as r:
        b = r.read(limit + 1)
    if len(b) > limit:
        raise Problem("The update is bigger than expected, so it was not installed.")
    return b


def check():
    """Return details of a newer version, or None."""
    try:
        j = json.loads(get("latest.json", 50_000))
        ok = (re.fullmatch(r"\d+\.\d+\.\d+", j["version"]) and re.fullmatch(r"releases/contour-[\d.]+\.zip", j["file"])
              and re.fullmatch(r"[0-9a-f]{64}", j["sha256"]))
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise Problem("GitHub couldn't be reached. Try again later.")
    except OSError:
        raise Problem("Couldn't check for updates. Is this PC online?")
    except (ValueError, KeyError, TypeError):
        raise Problem("The update information couldn't be read.")
    if not ok:
        raise Problem("The update information couldn't be read.")
    if num(j["version"]) <= num(VERSION):
        return None
    return {"version": j["version"], "file": j["file"], "sha256": j["sha256"], "notes": [str(n)[:200] for n in j.get("notes", [])][:6]}


def install(u):
    """Download into its own folder and point the launcher at it. The running version isn't touched."""
    if not INSTALLED:
        raise Problem("Run Install Contour.bat first, then updates can install themselves.")
    try:
        blob = get(u["file"], LIMIT)
    except OSError:
        raise Problem("The download didn't finish. Nothing was changed.")
    if hashlib.sha256(blob).hexdigest() != u["sha256"]:
        raise Problem("The download was damaged. Nothing was changed.")
    new = os.path.join(HOME, "versions", u["version"])
    tmp = new + ".part"
    shutil.rmtree(tmp, ignore_errors=True)
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            total = 0
            for i in z.infolist():
                parts = i.filename.split("/")
                if i.is_dir():
                    continue
                total += i.file_size
                if ("\\" in i.filename or ":" in i.filename or i.filename.startswith("/") or ".." in parts
                        or not i.filename.lower().endswith(KINDS) or total > LIMIT * 2):
                    raise Problem("The update contained something unexpected, so it was not installed.")
                dest = os.path.join(tmp, *parts)
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                with z.open(i) as a, open(dest, "wb") as b:
                    shutil.copyfileobj(a, b)
        with open(os.path.join(tmp, "version.json"), encoding="utf-8") as h:
            if json.load(h)["version"] != u["version"]:
                raise Problem("The update didn't match its version number, so it was not installed.")
        for f in os.listdir(tmp):
            if f.endswith(".py"):
                with open(os.path.join(tmp, f), encoding="utf-8") as h:
                    compile(h.read(), f, "exec")
        needs = lambda d: open(os.path.join(d, "requirements.txt"), encoding="utf-8").read().split()
        if needs(tmp) != needs(HERE):
            exe = os.path.join(os.path.dirname(sys.executable), "python.exe") if os.name == "nt" else sys.executable
            r = subprocess.run([exe, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "-r",
                                os.path.join(tmp, "requirements.txt")], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            if r.returncode:
                raise Problem("A part the update needs couldn't be downloaded. Nothing was changed.")
        shutil.rmtree(new, ignore_errors=True)
        os.replace(tmp, new)
    except (zipfile.BadZipFile, SyntaxError, OSError, ValueError, KeyError):
        raise Problem("The update couldn't be unpacked. Nothing was changed.")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    import launch
    launch.STATE = os.path.join(HOME, "state.json")
    launch.write({"current": u["version"], "previous": VERSION, "good": VERSION})


def confirm():
    """Called once this version is up and running."""
    if not INSTALLED:
        return ""
    import launch
    launch.STATE = os.path.join(HOME, "state.json")
    s = launch.read()
    failed = s.pop("failed", "")
    s["good"] = VERSION
    launch.write(s)
    # keep the launcher itself current, and drop versions older than the last one
    with open(os.path.join(HERE, "launch.py"), "rb") as a, open(os.path.join(HOME, "launch.py"), "rb") as b:
        fresh = a.read()
        stale = fresh != b.read()
    if stale:
        with open(os.path.join(HOME, "launch.py.tmp"), "wb") as h:
            h.write(fresh)
        os.replace(os.path.join(HOME, "launch.py.tmp"), os.path.join(HOME, "launch.py"))
    for d in os.listdir(os.path.join(HOME, "versions")):
        if d not in (s["current"], s.get("previous")):
            shutil.rmtree(os.path.join(HOME, "versions", d), ignore_errors=True)
    return failed
