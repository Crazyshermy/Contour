"""Where each light sits, so effects can move across the desk."""

def _keys():
    K = {}
    def row(y, x, items):
        for it in items:
            if isinstance(it, (int, float)):
                x += it
                continue
            name, w = it if isinstance(it, tuple) else (it, 1)
            K["Key: " + name] = [x, y, w, 1]
            x += w
    row(0, 0, ["Escape", 1, "F1", "F2", "F3", "F4", .5, "F5", "F6", "F7", "F8", .5, "F9", "F10", "F11", "F12",
               .25, "Print Screen", "Scroll Lock", "Pause/Break"])
    row(1.3, 0, ["`", *"1234567890", "-", "=", ("Backspace", 2), .25, "Insert", "Home", "Page Up",
                 .25, "Num Lock", "Number Pad /", "Number Pad *", "Number Pad -"])
    row(2.3, 0, [("Tab", 1.5), *"QWERTYUIOP", "[", "]", ("\\ (ANSI)", 1.5), .25, "Delete", "End", "Page Down",
                 .25, "Number Pad 7", "Number Pad 8", "Number Pad 9", "Number Pad +"])
    row(3.3, 0, [("Caps Lock", 1.75), *"ASDFGHJKL", ";", "'", ("Enter", 2.25), 3.5,
                 "Number Pad 4", "Number Pad 5", "Number Pad 6"])
    row(4.3, 0, [("Left Shift", 2.25), *"ZXCVBNM", ",", ".", "/", ("Right Shift", 2.75), 1.25, "Up Arrow", 1.25,
                 "Number Pad 1", "Number Pad 2", "Number Pad 3", "Number Pad Enter"])
    row(5.3, 0, [("Left Control", 1.5), ("Left Windows", 1), ("Left Alt", 1.25), ("Space", 6.5), ("Right Alt", 1.25),
                 ("Right Windows", 1), ("Menu", 1), ("Right Control", 1.5), .25, "Left Arrow", "Down Arrow",
                 "Right Arrow", .25, ("Number Pad 0", 2), "Number Pad ."])
    K["Key: Number Pad +"][3] = K["Key: Number Pad Enter"][3] = 2
    row(-1.05, 3.5, ["Profile", "Brightness", "Lock"])
    row(-1.05, 9.3, [("Logo Left", 1.3), ("Logo Right", 1.3)])
    row(0, 18.5, ["Media Stop", "Media Previous", "Media Play/Pause", "Media Next"])
    row(-1.05, 18.5, ["Media Mute"])
    return K

KEYS = _keys()
KB_W, KB_TOP, KB_BOTTOM = 22.5, -1.05, 6.3

# rough places on the desk, in key widths, for everything that is not a keyboard
SPOT = {"mouse": (26, 3, 2.4, 3.6), "gpu": (4, -5, 8, 1), "headset": (-5, 2, 2, 3), "cooler": (8, -8, 3, 3),
        "motherboard": (8, -7, 8, 3), "ram": (14, -7, 2, 3), "mousemat": (24, 3, 8, 6), "strip": (0, -4, 22, 1)}


def place(dev):
    """Return [(x, y)] for every light of a device."""
    n = len(dev["leds"])
    if dev["kind"] == "keyboard":
        out = []
        for i, name in enumerate(dev["leds"]):
            k = KEYS.get(name)
            out.append((k[0] + k[2] / 2, k[1] + k[3] / 2) if k else ((i % 22) + .5, -.5))
        return out
    x, y, w, h = SPOT.get(dev["kind"], (0, 9, 22, 1))
    if dev["kind"] == "mouse":
        out, li, ri = [], 0, 0
        for name in dev["leds"]:
            low = name.lower()
            if low.startswith("left"):
                out.append((x, y + h * (li % 10) / 9)); li += 1
            elif low.startswith("right"):
                out.append((x + w, y + h * (ri % 10) / 9)); ri += 1
            else:
                out.append((x + w / 2, y + h * .2))
        return out
    return [(x + w * (i + .5) / max(n, 1), y + h / 2) for i in range(n)]
