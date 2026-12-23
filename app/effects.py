"""Everyday effects. Each one is a pure function of position and time."""
import colorsys, math
from rocket import mix


def hexc(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def field(x, y, t):
    """Smooth rolling hills, used for the contour effect."""
    return (math.sin(x * .31 + t * .33) + math.sin(y * .62 - t * .27 + x * .13)
            + math.sin((x + y) * .23 + t * .19) + math.sin(math.hypot(x - 14, y * 1.7 - 3) * .42 - t * .4))


def color(name, x, y, t, a, b, i=0):
    if name == "solid":
        return a
    if name == "breathe":
        s = .5 + .5 * math.sin(t * 1.2)
        return mix((0, 0, 0), mix(a, b, .5 + .5 * math.sin(t * .6)), .08 + .92 * s * s)
    if name == "wave":
        return mix(a, b, .5 + .5 * math.sin(x * .42 - t * 1.7 + y * .25))
    if name == "contour":
        h = field(x, y, t) * 1.25
        line = 1 - abs((h % 1) - .5) * 2
        k = max(0, min(1, (line - .42) / .34))
        return mix(mix((0, 0, 0), b, .45), a, k * k * (3 - 2 * k))
    if name == "rain":
        col = math.sin(math.floor(x) * 91.7) * 43758.5
        col -= math.floor(col)
        head = ((t * (.45 + .5 * col) + col * 7) % 1) * 13 - 3
        d = head - y
        return mix(mix((0, 0, 0), b, .16), a, math.exp(-d * .8) if d >= 0 else 0)
    if name == "spectrum":
        return tuple(255 * v for v in colorsys.hsv_to_rgb((x * .028 + y * .02 - t * .09) % 1, 1, 1))
    return (0, 0, 0)
