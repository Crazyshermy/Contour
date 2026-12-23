"""Starts the current version of Contour, and steps back if a new one won't start."""
import json, os, subprocess, sys, time

HOME = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HOME, "state.json")
RESTART = 42                    # main.py leaves with this after installing an update
PATIENCE = 40                   # seconds a new version gets to prove it works


def read():
    with open(STATE, encoding="utf-8") as h:
        return json.load(h)


def write(s):
    with open(STATE + ".tmp", "w", encoding="utf-8") as h:
        json.dump(s, h)
    os.replace(STATE + ".tmp", STATE)


def run(args):
    while True:
        s = read()
        main = os.path.join(HOME, "versions", s["current"], "main.py")
        born, killed = time.monotonic(), False
        p = subprocess.Popen([sys.executable, main] + args, cwd=HOME) if os.path.isfile(main) else None
        while p and p.poll() is None:
            time.sleep(.5)
            if not killed and time.monotonic() - born > PATIENCE and read().get("good") != s["current"]:
                p.kill()
                killed = True
        code = p.returncode if p else 1
        now = read()
        if code == RESTART:
            args = ["--quiet", "--restarted"]
        elif (code or killed) and now.get("good") != now["current"] and now.get("previous"):
            write({"current": now["previous"], "previous": None, "good": now["previous"], "failed": now["current"]})
            args = ["--quiet", "--restarted"]
        else:
            return code


if __name__ == "__main__":
    sys.exit(run(sys.argv[1:]))
