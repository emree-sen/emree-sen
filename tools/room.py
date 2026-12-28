"""The banner: a desk by a window, by day and by night.

Every lit pixel is a (material, level) pair. A material has a six-step ramp
per theme (0 = outline, 3 = base, 5 = highlight); shadows lean blue, lights
lean yellow, and the night ramps turn warm at the top so lamp light reads as
lamp light. A light map (window by day; lamp, monitor and LED board by night)
raises or lowers levels through a 4x4 ordered dither. Emissive pixels (sky,
screen, LEDs, bulb) keep their colour.

The bookshelf, the lamp and the plant come from art/pixellab-day.png, a
PixelLab (pixflux) redraw of this scene's day render: inside each object's
box its pixels replace ours, except where they look like wall or desk. At
night they are relit with the same light map, so both themes show the same
objects.
"""

import colorsys
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(__file__))
from pixel import Canvas  # noqa: E402

W, H = 268, 84
BORROWED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "art", "pixellab-day.png")
BAYER = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]

# ---------------------------------------------------------------- colour


def rgb(c):
    return tuple(int(c[i:i + 2], 16) / 255 for i in (1, 3, 5))


def hexc(t):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v * 255))) for v in t)


def mix(a, b, t):
    a, b = rgb(a), rgb(b)
    return hexc(tuple(x + (y - x) * t for x, y in zip(a, b)))


def scale(c, k):
    return hexc(tuple(v * k for v in rgb(c)))


def _toward(h, target, amount):
    d = ((target - h + 540) % 360) - 180
    return (h + max(-amount, min(amount, d))) % 360


def day_ramp(base):
    h, l, s = colorsys.rgb_to_hls(*rgb(base))
    h *= 360
    out = []
    for k in range(6):
        d = k - 3
        if d < 0:
            hh, ll, ss = _toward(h, 250, 10 * -d), l + d * 0.115, min(1, s + 0.05 * -d)
        elif d > 0:
            hh, ll, ss = _toward(h, 55, 7 * d), l + d * 0.095, max(0, s - 0.07 * d)
        else:
            hh, ll, ss = h, l, s
        out.append(hexc(colorsys.hls_to_rgb(hh / 360, max(0.035, min(0.96, ll)), ss)))
    return out


def night_ramp(base):
    d = day_ramp(base)
    mood = lambda c: scale(mix(c, "#1e2448", 0.5), 0.72)  # noqa: E731
    warm = lambda c, t: scale(mix(c, "#ffb066", t), 0.94)  # noqa: E731
    return [mood(d[0]), mood(d[1]), mood(d[2]), mood(d[3]), warm(d[3], 0.28), warm(d[4], 0.34)]


MATERIALS = {
    "wall": "#9db7c4", "wood": "#a8703f", "floor": "#7a5a48", "metal": "#4a5068",
    "plastic": "#a7adbf", "lamp": "#f2a516", "plant": "#4c9a52", "pot": "#c4683f",
    "ceramic": "#d9dde8", "fabric": "#d9902a", "brass": "#d4a73a", "coffee": "#6a3e26",
    "cream": "#efe4cf", "chair": "#3d6f7d",
    "b1": "#b8463e", "b2": "#3f63a8", "b3": "#4f8a57", "b4": "#d4a03a", "b5": "#7253a0",
    "b6": "#d9cbb0", "b7": "#3a8f99", "pine": "#2f7d4c",
}
RAMPS = {
    "light": {m: day_ramp(c) for m, c in MATERIALS.items()},
    "dark": {m: night_ramp(c) for m, c in MATERIALS.items()},
}

# ---------------------------------------------------------------- scene


class Layer:
    """Cells are (material, level) or ("E", colour)."""

    def __init__(self):
        self.cells = {}

    def put(self, x, y, mat, lvl=3):
        if 0 <= x < W and 0 <= y < H:
            self.cells[(x, y)] = (mat, lvl)

    def emit(self, x, y, color):
        if 0 <= x < W and 0 <= y < H:
            self.cells[(x, y)] = ("E", color)

    def rect(self, x, y, w, h, mat, lvl=3):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.put(xx, yy, mat, lvl)


def render(layer, theme, light):
    cv = Canvas(W, H)
    ramps = RAMPS[theme]
    for (x, y), (mat, lvl) in layer.cells.items():
        if mat == "E":
            cv.set(x, y, lvl)
            continue
        b = ((BAYER[y % 4][x % 4] + 0.5) / 16 - 0.5) * 0.4  # dither only near a band's edge
        adj = math.floor(light(x, y) + 0.5 + b)
        cv.set(x, y, ramps[mat][max(0, min(5, lvl + adj))])
    return cv


def inside_poly(px, py, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi = pts[i]
        xj, yj = pts[j]
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def outline_of(points):
    pts = set(points)
    ring = set()
    for x, y in pts:
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            if (x + dx, y + dy) not in pts:
                ring.add((x + dx, y + dy))
    return ring


# ---------------------------------------------------------------- pieces

DESK_Y = 55  # first row of the desk's top surface


def wall(L, glass):
    for y in range(DESK_Y):
        for x in range(W):
            if glass(x, y):
                continue
            lvl = 3
            if (x % 10 == 0 and y % 10 == 2) or (x % 10 == 5 and y % 10 == 7):
                lvl = 4
            if y == 0:
                lvl = 2
            if y == DESK_Y - 1:
                lvl = 2
            L.put(x, y, "wall", lvl)


def desk(L, rnd):
    for x in range(W):
        for y in range(DESK_Y, DESK_Y + 4):
            L.put(x, y, "wood", 3)
        L.put(x, DESK_Y, "wood", 2)
        L.put(x, DESK_Y + 4, "wood", 4)
        L.put(x, DESK_Y + 5, "wood", 3)
        L.put(x, DESK_Y + 6, "wood", 1)
    for _ in range(26):  # grain
        x, y, n = rnd.randrange(W), rnd.randrange(DESK_Y + 1, DESK_Y + 4), rnd.randrange(3, 9)
        for i in range(n):
            L.put(x + i, y, "wood", 2 if rnd.random() < 0.8 else 4)
    top = DESK_Y + 7
    for y in range(top, H):  # knee space: wall in shadow, then floor
        for x in range(W):
            if y >= H - 6:
                L.put(x, y, "floor", 2 if (x + (y // 3) * 7) % 23 == 0 else 3 if y > H - 6 else 4)
            else:
                L.put(x, y, "wall", 0 if y < top + 3 else 1)
    for x0, x1 in ((2, 70), (194, 266)):  # cabinets
        for y in range(top, H - 1):
            for x in range(x0, x1):
                edge = x in (x0, x1 - 1)
                L.put(x, y, "wood", 0 if edge else (2 if x == x0 + 1 else 3))
        for x in range(x0, x1):
            L.put(x, H - 1, "wood", 0)
        for dy in (top + 2, top + 12):
            for y in range(dy, dy + 9):
                for x in range(x0 + 3, x1 - 3):
                    lvl = 3
                    if y == dy or x == x0 + 3:
                        lvl = 1
                    elif y == dy + 8 or x == x1 - 4:
                        lvl = 4
                    L.put(x, y, "wood", lvl)
            kx = (x0 + x1) // 2
            for x in range(kx - 3, kx + 3):
                L.put(x, dy + 4, "brass", 4 if x < kx else 3)
                L.put(x, dy + 5, "brass", 1)


def shelf(L, rnd):
    x0, x1, y0 = 5, 48, 3
    boards = [y0, 18, 34, 50]
    for y in range(y0, 53):
        for x in range(x0, x1):
            L.put(x, y, "wood", 1)
    for y in range(y0, 53):
        for x in (x0, x0 + 1):
            L.put(x, y, "wood", 0 if x == x0 else 2)
        for x in (x1 - 2, x1 - 1):
            L.put(x, y, "wood", 0 if x == x1 - 1 else 4)
    for by in boards:
        for x in range(x0, x1):
            L.put(x, by, "wood", 5 if 0 < x - x0 < x1 - x0 - 1 else 0)
            L.put(x, by + 1, "wood", 3)
            L.put(x, by + 2, "wood", 0)
        for x in range(x0 + 2, x1 - 2):
            L.put(x, by + 3, "wood", 0)
    for x in range(x0, x1):
        L.put(x, y0 - 1, "wood", 0)
    for y in range(y0, 53):
        L.put(x1, y + 1, "wall", 1)
    for x in range(x0 + 1, x1 + 1):
        L.put(x, 53, "wall", 1)

    def book(x, base, w, h, mat, lean=0):
        for r in range(h):
            s = (r * lean) // max(1, h)
            for i in range(w):
                lvl = 3
                if i == 0:
                    lvl = 1
                elif i == w - 1:
                    lvl = 4
                if r == h - 1:
                    lvl = 4 if i else 2
                if r in (h - 3, 3) and 0 < i < w - 1:
                    lvl = 5
                L.put(x + i + s, base - r, mat, lvl)

    mats = ["b1", "b2", "b3", "b4", "b5", "b6", "b7"]
    rows = [(6, 17), (21, 33), (37, 49)]
    for n, (top, base) in enumerate(rows):
        x = x0 + 3
        while x < x1 - 4:
            if n == 1 and x > x0 + 22 and x < x0 + 26:  # a lying stack
                for k, mat in enumerate(rnd.sample(mats, 3)):
                    for i in range(12 - k * 2):
                        for r in range(2):
                            L.put(x + i, base - k * 2 - r, mat, 4 if r else (1 if i == 0 else 3))
                x += 14
                continue
            if n == 2 and x > x0 + 26:  # a little plant
                for i in range(6):
                    for r in range(4):
                        L.put(x + i, base - r, "pot", 1 if i == 0 else 4 if i == 5 else 3)
                for dx, dy, lv in [(1, -5, 3), (3, -6, 4), (4, -8, 3), (2, -8, 4), (0, -7, 2), (5, -6, 3), (3, -10, 4)]:
                    for i in range(2):
                        L.put(x + dx + i, base + dy, "plant", lv + (1 if i else 0) - 1)
                x += 8
                continue
            w, h = rnd.choice([2, 3, 3, 4]), rnd.randrange(base - top - 3, base - top + 1)
            lean = 2 if rnd.random() < 0.1 else 0
            book(x, base, w, h, rnd.choice(mats), lean)
            x += w + (lean > 0)


LED_FONT = {
    "E": ["###", "#..", "##.", "#..", "###"],
    "M": ["#...#", "##.##", "#.#.#", "#...#", "#...#"],
    "R": ["##.", "#.#", "##.", "#.#", "#.#"],
    "Ş": [".##", "#..", ".#.", "..#", "##.", ".#."],
    "N": ["#..#", "##.#", "#.##", "#..#", "#..#"],
    "2": [".##.", "#..#", "..#.", ".#..", "####"],
    "0": [".##.", "#..#", "#..#", "#..#", ".##."],
    "7": ["####", "...#", "..#.", ".#..", ".#.."],
    "*": ["...", ".#.", "###", ".#.", "..."],
}
BOARD = (52, 1, 71, 19)  # x, y, w, h of the LED board, frame included


def led_letters(words="EMRE ŞEN", col=0):
    """Lit LED positions per letter, on a 2 px pitch inside the board."""
    bx, by, bw, bh = BOARD
    letters = []
    for ch in words:
        if ch == " ":
            col += 2
            continue
        rows = LED_FONT[ch]
        dots = {(bx + 4 + (col + x) * 2, by + 4 + y * 2) for y, r in enumerate(rows) for x, c in enumerate(r) if c == "#"}
        letters.append(dots)
        col += len(rows[0]) + 1
    return letters


def led_board(L):
    """The board's frame and its unlit LED grid (lit LEDs are a layer of their own)."""
    bx, by, bw, bh = BOARD
    for y in range(by, by + bh):
        for x in range(bx, bx + bw):
            edge = x in (bx, bx + bw - 1) or y in (by, by + bh - 1)
            rim = x in (bx + 1, bx + bw - 2) or y in (by + 1, by + bh - 2)
            if edge:
                L.put(x, y, "metal", 0)
            elif rim:
                L.put(x, y, "metal", 4 if (y == by + 1 or x == bx + 1) else 2)
            else:
                lit = (x - bx - 4) % 2 == 0 and (y - by - 4) % 2 == 0 and x < bx + bw - 3 and y < by + bh - 3
                L.emit(x, y, "#2b1d18" if lit else "#0e0f15")
    for x in (bx + 10, bx + bw - 11):  # two wires to the ceiling
        for y in range(0, by):
            L.put(x, y, "metal", 1)


def lamp(L, night):
    bx, by = 70, DESK_Y + 2
    for y in range(by - 2, by + 2):  # base
        for x in range(bx - 7, bx + 8):
            if ((x - bx) / 7.4) ** 2 + ((y - by + 0.3) / 2.2) ** 2 <= 1:
                top = y <= by - 1
                L.put(x, y, "metal", 4 if top and x > bx else 3 if top else 1)
    for p in outline_of([(x, y) for x in range(bx - 7, bx + 8) for y in range(by - 2, by + 2)
                         if ((x - bx) / 7.4) ** 2 + ((y - by + 0.3) / 2.2) ** 2 <= 1]):
        L.put(*p, "metal", 0)
    joints = [(bx, by - 2), (78, 33), (92, 25)]

    def rod(a, b):
        n = max(abs(b[0] - a[0]), abs(b[1] - a[1]))
        for i in range(n + 1):
            x = round(a[0] + (b[0] - a[0]) * i / n)
            y = round(a[1] + (b[1] - a[1]) * i / n)
            L.put(x - 1, y, "metal", 0)
            L.put(x, y, "metal", 2)
            L.put(x + 1, y, "metal", 4)
            L.put(x + 2, y, "metal", 0)

    rod(joints[0], joints[1])
    rod(joints[1], joints[2])
    for jx, jy in joints[1:]:
        for y in range(jy - 2, jy + 3):
            for x in range(jx - 2, jx + 3):
                d = (x - jx) ** 2 + (y - jy) ** 2
                if d <= 4.5:
                    L.put(x, y, "metal", 0 if d > 2.5 else (4 if x >= jx and y <= jy else 3))
    # the head: a truncated cone from the back (A) to the opening (B)
    A, B = (92, 24), (101, 33)
    ux, uy = B[0] - A[0], B[1] - A[1]
    ln = math.hypot(ux, uy)
    ux, uy = ux / ln, uy / ln
    nx, ny = -uy, ux
    pts = [(A[0] + nx * 2.2, A[1] + ny * 2.2), (B[0] + nx * 6, B[1] + ny * 6),
           (B[0] - nx * 6, B[1] - ny * 6), (A[0] - nx * 2.2, A[1] - ny * 2.2)]
    head = []
    for y in range(18, 42):
        for x in range(84, 110):
            if inside_poly(x + 0.5, y + 0.5, pts):
                head.append((x, y))
    for x, y in head:
        side = ((x + 0.5 - A[0]) * nx + (y + 0.5 - A[1]) * ny)
        along = ((x + 0.5 - A[0]) * ux + (y + 0.5 - A[1]) * uy) / ln
        lvl = 3 + (1 if side < -1.5 else 0) + (1 if side < -3.5 else 0) - (1 if side > 2.5 else 0)
        if along < 0.12:
            lvl -= 1
        L.put(x, y, "lamp", max(1, min(5, lvl)))
    for p in outline_of(head):
        L.put(*p, "lamp", 0)
    for t in range(-5, 6):  # the opening
        x = round(B[0] + nx * t + ux * 0.6)
        y = round(B[1] + ny * t + uy * 0.6)
        if night:
            L.emit(x, y, "#fff4c9" if abs(t) < 4 else "#ffd36b")
        else:
            L.put(x, y, "ceramic", 4)
    return (B[0] + ux * 2, B[1] + uy * 2)


MON = (110, 20, 46, 32)  # x, y, w, h of the monitor body


def monitor(L):
    x0, y0, w, h = MON
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            edge = x in (x0, x0 + w - 1) or y in (y0, y0 + h - 1)
            lvl = 2
            if y == y0 + 1 or x == x0 + 1:
                lvl = 3
            if x == x0 + w - 2:
                lvl = 1
            if y >= y0 + h - 5:
                lvl = 2 if y < y0 + h - 2 else 1
            L.put(x, y, "metal", 0 if edge else lvl)
    L.emit(x0 + w - 5, y0 + h - 3, "#6fe0ff")
    cx = x0 + w // 2
    for y in range(y0 + h, DESK_Y + 1):
        for x in range(cx - 3, cx + 3):
            L.put(x, y, "metal", 0 if x in (cx - 3, cx + 2) else (3 if x < cx else 2))
    for y in range(DESK_Y, DESK_Y + 3):
        for x in range(cx - 10, cx + 10):
            if ((x - cx + 0.5) / 10) ** 2 + ((y - DESK_Y - 1) / 1.8) ** 2 <= 1:
                L.put(x, y, "metal", 4 if y == DESK_Y else 3 if y == DESK_Y + 1 else 1)
    return (x0 + 3, y0 + 3, w - 6, h - 9)


def screen(theme):
    """The screen's code: line numbers, syntax-coloured tokens and a cursor."""
    sx, sy, sw, sh = 113, 23, 40, 23
    E = Layer()
    for y in range(sy, sy + sh):
        for x in range(sx, sx + sw):
            E.emit(x, y, "#121626" if y % 2 else "#0f1322")
    for x in range(sx, sx + 5):
        for y in range(sy, sy + sh):
            E.emit(x, y, "#161b2e")
    lines = [
        [(0, "#ff7b72", 5), (1, "#d2a8ff", 7), (1, "#e6edf3", 3)],
        [(2, "#79c0ff", 4), (1, "#e6edf3", 2), (1, "#ffa657", 9)],
        [(2, "#ff7b72", 3), (1, "#7ee787", 12)],
        [(2, "#79c0ff", 6), (1, "#e6edf3", 1), (1, "#d2a8ff", 5), (1, "#e6edf3", 2)],
        [(0, "#e6edf3", 1)],
        [(0, "#8b949e", 14)],
        [(0, "#ff7b72", 5), (1, "#79c0ff", 8)],
    ]
    cursor_at = None
    for i, toks in enumerate(lines):
        y = sy + 2 + i * 3
        E.emit(sx + 1, y, "#484f58")
        E.emit(sx + 2, y, "#484f58")
        x = sx + 7
        for indent, color, n in toks:
            x += indent * 2 if toks.index((indent, color, n)) == 0 else 1
            for k in range(n):
                E.emit(x + k, y, color)
            x += n
        cursor_at = (x + 1, y)
    cur = Layer()
    cur.emit(cursor_at[0], cursor_at[1], "#e6edf3")
    cur.emit(cursor_at[0] + 1, cursor_at[1], "#e6edf3")
    cur.emit(cursor_at[0], cursor_at[1] - 1, "#e6edf3")
    cur.emit(cursor_at[0] + 1, cursor_at[1] - 1, "#e6edf3")
    return E, cur


def keyboard(L):
    x0, x1 = 114, 152
    for x in range(x0, x1):
        L.put(x, DESK_Y + 1, "plastic", 0 if x in (x0, x1 - 1) else 1)
        L.put(x, DESK_Y + 2, "plastic", 0 if x in (x0, x1 - 1) else (4 if x % 2 else 3))
        L.put(x, DESK_Y + 3, "plastic", 0 if x in (x0, x1 - 1) else (4 if (x + 1) % 2 else 3))
        L.put(x, DESK_Y + 4, "plastic", 1)
    for x in range(157, 161):
        L.put(x, DESK_Y + 2, "plastic", 0 if x in (157, 160) else 4)
        L.put(x, DESK_Y + 3, "plastic", 0 if x in (157, 160) else 3)
        L.put(x, DESK_Y + 4, "plastic", 1)


def mug(L):
    x0, top, bottom = 166, 46, DESK_Y + 2
    for y in range(top, bottom):
        for i, x in enumerate(range(x0, x0 + 8)):
            lvl = [1, 2, 3, 4, 4, 3, 3, 2][i]
            if y == top:
                lvl = 5
            if y in (top + 4, top + 5):
                L.put(x, y, "lamp", lvl)
                continue
            L.put(x, y, "ceramic", lvl)
    for x in range(x0 + 1, x0 + 7):
        L.put(x, top + 1, "coffee", 2 if x < x0 + 5 else 3)
    ring = outline_of([(x, y) for x in range(x0, x0 + 8) for y in range(top, bottom)])
    for p in ring:
        L.put(*p, "ceramic", 0)
    for y in range(top + 2, top + 8):
        L.put(x0 + 9 + (1 if top + 3 <= y <= top + 6 else 0), y, "ceramic", 0)
    for y in range(top + 3, top + 7):
        L.put(x0 + 9, y, "ceramic", 3)
    L.put(x0 + 8, top + 2, "ceramic", 0)
    L.put(x0 + 8, top + 7, "ceramic", 0)


def clock(L, night, newyear=False):
    cx, cy, r = 176, 17, 7
    pts = [(x, y) for x in range(cx - r - 1, cx + r + 2) for y in range(cy - r - 1, cy + r + 2)
           if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r]
    for x, y in pts:
        d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
        if d > r - 1.2:
            L.put(x, y, "wood", 4 if (x > cx and y < cy) else 2)
        else:
            L.put(x, y, "cream", 4 if (x - cx) + (cy - y) > 2 else 3)
    for p in outline_of(pts):
        L.put(*p, "wood", 0)
    for dx, dy in [(0, -5), (5, 0), (0, 4), (-5, 0)]:
        L.put(cx + dx, cy + dy, "metal", 1)
    hour, minute = ((23, 58) if newyear else (23, 40)) if night else (14, 5)
    for length, ang in [(3, (hour % 12 + minute / 60) / 12), (5, minute / 60)]:
        a = ang * 2 * math.pi
        for i in range(length + 1):
            L.put(round(cx + math.sin(a) * i), round(cy - math.cos(a) * i), "metal", 0)
    L.put(cx, cy, "lamp", 2)


WIN = (196, 5, 56, 40)  # frame x, y, w, h


def window(L):
    x0, y0, w, h = WIN
    gx0, gy0, gx1, gy1 = x0 + 4, y0 + 4, x0 + w - 4, y0 + h - 4
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            if gx0 <= x < gx1 and gy0 <= y < gy1:
                continue
            outer = x in (x0, x0 + w - 1) or y in (y0, y0 + h - 1)
            inner = x in (gx0 - 1, gx1) or y in (gy0 - 1, gy1)
            lvl = 0 if outer else (1 if inner and (y == gy0 - 1 or x == gx0 - 1) else 4 if inner else 3)
            if y == y0 + 1 and not outer:
                lvl = 4
            L.put(x, y, "wood", lvl)
    mx, my = (gx0 + gx1) // 2, (gy0 + gy1) // 2
    for y in range(gy0, gy1):
        L.put(mx - 1, y, "wood", 2)
        L.put(mx, y, "wood", 4)
    for x in range(gx0, gx1):
        L.put(x, my - 1, "wood", 4)
        L.put(x, my, "wood", 2)
    for x in range(x0 - 4, x0 + w + 4):  # sill
        L.put(x, y0 + h, "wood", 5)
        L.put(x, y0 + h + 1, "wood", 3)
        L.put(x, y0 + h + 2, "wood", 1)
        L.put(x, y0 + h + 3, "wall", 1)
    for x in range(x0 - 12, x0 + w + 6):  # rod
        L.put(x, y0 - 3, "metal", 3)
        L.put(x, y0 - 2, "metal", 1)
    for y in range(y0 - 3, y0 + h + 6):  # curtain, tied at two thirds
        tie = y0 + 26
        for i in range(12):
            x = x0 - 10 + i
            pinch = 3 if abs(y - tie) <= 1 else (2 if abs(y - tie) <= 4 else 0)
            if i < pinch or i >= 12 - pinch // 2:
                continue
            fold = [2, 3, 4, 3, 2, 3, 4, 4, 3, 2, 3, 2][i]
            L.put(x, y, "fabric", fold if y < y0 + h + 5 else 1)
        if abs(y - tie) <= 1:
            for x in range(x0 - 8, x0 + 2):
                L.put(x, y, "brass", 4 if y == tie - 1 else 2)
    return gx0, gy0, gx1, gy1


def glass_test():
    x0, y0, w, h = WIN
    return lambda x, y: x0 + 4 <= x < x0 + w - 4 and y0 + 4 <= y < y0 + h - 4


def plant(L):
    px = 251
    for y in range(DESK_Y - 8, DESK_Y + 2):
        k = (y - (DESK_Y - 8)) // 4
        for x in range(px + k // 2, px + 13 - k // 2):
            i = x - px
            lvl = 2 if i < 3 else 4 if i > 9 else 3
            if y == DESK_Y - 8:
                lvl = 4
            L.put(x, y, "pot", lvl)
    for y in range(DESK_Y - 8, DESK_Y + 2):
        L.put(px - 1 + (y - DESK_Y + 8) // 8, y, "pot", 0)
    leaves = [(256, 38, 3.2), (251, 41, 2.6), (262, 40, 3.0), (258, 32, 2.8), (249, 35, 2.2),
              (265, 34, 2.6), (254, 28, 2.2), (262, 27, 2.0)]
    for cx, cy, r in leaves:
        pts = [(x, y) for x in range(int(cx - r - 1), int(cx + r + 2)) for y in range(int(cy - r - 1), int(cy + r + 2))
               if ((x + 0.5 - cx) / r) ** 2 + ((y + 0.5 - cy) / (r * 0.8)) ** 2 <= 1]
        for x, y in pts:
            nxv, nyv = (x + 0.5 - cx) / r, (y + 0.5 - cy) / r
            lvl = 3 + (1 if nxv > 0.1 else 0) + (1 if nyv < -0.4 and nxv > 0 else 0) - (1 if nyv > 0.4 else 0)
            L.put(x, y, "plant", lvl)
        for p in outline_of(pts):
            if p not in L.cells or L.cells[p][0] != "plant":
                L.put(*p, "plant", 0)
    for y in range(40, DESK_Y - 8):
        L.put(256, y, "plant", 1)


def chair(L):
    cx = 134
    pts = []
    for y in range(66, 79):
        half = 15 if 67 < y < 77 else 13
        for x in range(cx - half, cx + half):
            pts.append((x, y))
    for x, y in pts:
        lvl = 3
        if x < cx - 11:
            lvl = 2
        if x > cx + 10:
            lvl = 4
        if y == 67:
            lvl = 4
        if (x - cx) % 6 == 0 and 68 < y < 76:
            lvl = 2
        L.put(x, y, "chair", lvl)
    for p in outline_of(pts):
        L.put(*p, "chair", 0)
    for y in range(80, H - 2):
        L.put(cx - 1, y, "metal", 2)
        L.put(cx, y, "metal", 4)
    for x in range(cx - 12, cx + 12):
        L.put(x, H - 2, "metal", 1 if abs(x - cx) > 2 else 3)
    for wx in (cx - 12, cx - 1, cx + 10):
        L.put(wx, H - 1, "metal", 0)
        L.put(wx + 1, H - 1, "metal", 0)


def cast_shadows(L, theme, lamp_x):
    """Darken wall pixels that an object hides from the light."""
    solid = {p for p, (m, _) in L.cells.items() if m not in ("wall", "E") and p[1] < DESK_Y}
    for (x, y), (m, lvl) in list(L.cells.items()):
        if m != "wall" or y >= DESK_Y:
            continue
        if theme == "light":
            src = (x + 3, y - 2)
        else:
            src = (x - 2, y - 1) if x > lamp_x else (x + 2, y - 1)
        if src in solid:
            L.cells[(x, y)] = ("wall", lvl - 1)


# ---------------------------------------------------------------- outside


def outside(theme, rnd):
    x0, y0, w, h = WIN
    gx0, gy0, gx1, gy1 = x0 + 4, y0 + 4, x0 + w - 4, y0 + h - 4
    O = Layer()
    night = theme == "dark"
    for y in range(H):
        t = max(0, min(1, (y - gy0) / (gy1 - gy0)))
        for x in range(W):
            c = mix("#0b0d26", "#24215a", t) if night else mix("#6fc0f0", "#cdeefc", t)
            O.emit(x, y, c)
    if night:
        for y in range(9, 17):
            for x in range(206, 214):
                if (x - 209.5) ** 2 + (y - 12.5) ** 2 <= 9 and (x - 211) ** 2 + (y - 11.5) ** 2 > 6:
                    O.emit(x, y, "#fff3c4")
    lights = []
    far, near = ("#1a1f42", "#141834") if night else ("#a9c2d6", "#86a3bb")
    for tone, base, hmin, hmax, wmin in ((far, gy1 - 6, 6, 12, 4), (near, gy1, 4, 10, 5)):
        x = gx0 - 2
        while x < gx1 + 2:
            bw, bh = rnd.randrange(wmin, wmin + 5), rnd.randrange(hmin, hmax)
            for yy in range(base - bh, gy1 + 2):
                for xx in range(x, x + bw):
                    O.emit(xx, yy, tone)
                    if tone == near and night and (xx - x) % 2 == 1 and (yy - (base - bh)) % 3 == 1 and rnd.random() < 0.35:
                        lights.append((xx, yy))
            x += bw + rnd.choice([0, 0, 1])
    for xx, yy in lights:
        O.emit(xx, yy, "#ffd27a")
    return O, lights


# ---------------------------------------------------------------- borrowed objects

TAKE = [  # (box, the materials of ours that the borrowed pixels may replace)
    ((0, 0, 51, 57), {"wood", "b1", "b2", "b3", "b4", "b5", "b6", "b7", "pot", "plant"}),  # bookshelf
    ((58, 14, 110, 59), {"metal", "lamp", "ceramic"}),  # lamp
    ((238, 20, 268, 60), {"plant", "pot"}),  # plant
]


def _dist(a, b):
    return sum((p - q) ** 2 for p, q in zip(rgb(a), rgb(b))) ** 0.5


def night_rgb(c, adj):
    """A borrowed day colour under the night light, by light level."""
    mood = scale(mix(c, "#1e2448", 0.5), 0.72)
    warm = scale(mix(c, "#ffb066", 0.3), 0.96)
    if adj <= 0:
        return scale(mood, 1 + 0.12 * adj)
    return mix(mood, warm, 0.55) if adj == 1 else warm


def borrow(room, R, theme, light):
    from PIL import Image

    im = Image.open(BORROWED).convert("RGB")
    px = lambda x, y: "#%02x%02x%02x" % im.getpixel((x, y))  # noqa: E731
    wall_like = {px(x, y) for x in range(120, 160) for y in range(2, 14)} | \
                {px(x, y) for x in range(60, 100) for y in range(40, 52)}
    desk_like = {px(x, y) for x in range(176, 236) for y in range(DESK_Y, DESK_Y + 6)}
    bare = Layer()
    wall(bare, glass_test())
    bare_wall = render(bare, theme, light)
    for (x0, y0, x1, y1), mats in TAKE:
        for y in range(y0, min(y1, H)):
            for x in range(x0, min(x1, W)):
                m = R.cells.get((x, y), ("wall", 0))[0]
                if m == "E" or (m not in mats and m != "wall" and not (m == "wood" and y >= DESK_Y)):
                    continue
                c = px(x, y)
                if min(_dist(c, s) for s in wall_like) < 0.07:
                    if m == "wall":
                        room.set(x, y, bare_wall.get(x, y))
                    continue
                if y >= DESK_Y and min(_dist(c, s) for s in desk_like) < 0.09:
                    continue
                if theme == "dark":
                    b = ((BAYER[y % 4][x % 4] + 0.5) / 16 - 0.5) * 0.4
                    c = night_rgb(c, math.floor(light(x, y) + 0.5 + b))
                room.set(x, y, c)


# ---------------------------------------------------------------- new year
#
# scene(theme, newyear=True) adds these to the same room: a little tree and
# two presents on the desk, string lights over the shelf and along the
# ceiling, snow outside (on the roofs, on the ledge and falling), fireworks
# over the city by night, the clock at two to midnight and the LED board
# taking turns between the name and the year. A separate Random keeps the
# rest of the scene identical to the plain banner.

YEAR = "* 2027 *"
TREE_C = 186  # the tree's axis runs between x = 185 and 186
BULBS = ["#ff4d4d", "#ffd23f", "#4ee06a", "#4db8ff", "#ff7ad9"]
GARLAND = [((6, 4), (20, 4), 4), ((20, 4), (34, 4), 4), ((34, 4), (47, 4), 4),
           ((123, 3), (144, 3), 5), ((144, 3), (165, 3), 5), ((165, 3), (184, 3), 4)]


def tree(L, rnd):
    """A small potted pine with baubles; returns the points of its needles."""
    c, top_y = TREE_C, 27
    base = DESK_Y + 2
    for y in range(base - 6, base):  # the pot
        k = y - (base - 6)
        inset = 1 if k >= 4 else 0
        for x in range(c - 4 + inset, c + 4 - inset):
            i = x - (c - 4)
            L.put(x, y, "pot", 5 if k == 0 else 2 if i < 2 else 4 if i > 5 else 3)
    for p in outline_of([(x, y) for y in range(base - 6, base) for x in range(c - 4, c + 4)]):
        if p[1] < base:
            L.put(*p, "pot", 0)
    for y in (base - 8, base - 7):  # the trunk
        L.put(c - 1, y, "wood", 1)
        L.put(c, y, "wood", 3)
    tiers = [(top_y, 34, 0.6, 4.5), (32, 40, 1.8, 6.6), (38, 47, 2.6, 8.6)]
    pts, row_of = set(), {}
    for n, (t0, t1, h0, h1) in enumerate(tiers):
        for y in range(t0, t1 + 1):
            hw = h0 + (h1 - h0) * (y - t0) / (t1 - t0)
            for x in range(round(c - hw), round(c + hw)):
                if y == t1 and (x - c) % 3 == 1:  # a ragged hem
                    continue
                pts.add((x, y))
                row_of.setdefault((x, y), (n, hw))
    for (x, y) in pts:
        n, hw = row_of[(x, y)]
        rel = (x + 0.5 - c) / hw
        t0, t1 = tiers[n][0], tiers[n][1]
        lvl = 3 + (1 if rel > 0.35 else 0) - (1 if rel < -0.4 else 0)
        if y >= t1 - 1:
            lvl -= 1
        if n and y <= tiers[n - 1][1] + 1:  # under the tier above
            lvl -= 1
        if rnd.random() < 0.08:
            lvl += 1
        L.put(x, y, "pine", max(1, min(5, lvl)))
    for p in outline_of(pts):
        if p[1] < base - 8 or abs(p[0] + 0.5 - c) > 1:
            L.put(*p, "pine", 0)
    for bx, by, mat in [(184, 31, "b1"), (187, 36, "b4"), (181, 38, "b2"), (189, 42, "b1"),
                        (184, 44, "b5"), (179, 45, "b4"), (191, 46, "b2")]:
        for dx, dy, lvl in [(0, 0, 5), (1, 0, 3), (0, 1, 3), (1, 1, 2)]:
            L.put(bx + dx, by + dy, mat, lvl)
    return pts


def tree_bulbs(pts):
    """Fairy lights strung across the tree, every third pixel of three sloping lines."""
    c = TREE_C
    out = []
    for y0, x0, x1, slope in [(33, c - 3, c + 3, 0.35), (40, c - 5, c + 6, 0.3), (46, c - 7, c + 8, 0.25)]:
        for x in range(x0, x1, 3):
            y = round(y0 - (x - x0) * slope)
            if (x, y) in pts:
                out.append((x, y))
    return out


def tree_star():
    c = TREE_C
    rows = ["..#..", "#####", ".###.", ".#.#."]
    return {(c - 2 + x, 23 + y) for y, r in enumerate(rows) for x, ch in enumerate(r) if ch == "#"}


def gifts(L):
    """Two presents on the desk, under the window."""
    base = DESK_Y + 2
    for x0, w, h, mat, rib in ((221, 10, 8, "b1", "b4"), (232, 7, 6, "b2", "b6")):
        y0 = base - h
        rx = x0 + w // 2
        pts = [(x, y) for x in range(x0, x0 + w) for y in range(y0, base)]
        for x, y in pts:
            m = rib if x == rx or y == y0 + 3 else mat
            lvl = 3
            if x == x0:
                lvl = 2
            elif x == x0 + w - 1:
                lvl = 4
            if y == y0:
                lvl = 5
            elif y == y0 + 1:
                lvl = 2 if m == mat else 3
            L.put(x, y, m, lvl)
        for p in outline_of(pts):
            if p[1] < base:
                L.put(*p, mat, 0)
        for dx, dy, lvl in [(-2, -2, 4), (-1, -1, 3), (1, -1, 3), (2, -2, 4), (-3, -2, 0), (3, -2, 0),
                            (-2, -3, 0), (2, -3, 0), (-1, -2, 0), (1, -2, 0), (0, -1, 2)]:
            L.put(rx + dx, y0 + dy, rib, lvl)


def garland_path():
    """The wire of each swag, a parabola between two nails."""
    for (xa, ya), (xb, yb), sag in GARLAND:
        pts = []
        for x in range(xa, xb + 1):
            t = (x - xa) / (xb - xa)
            pts.append((x, round(ya + (yb - ya) * t + sag * 4 * t * (1 - t))))
        yield pts


def garland(L):
    """The wires and sockets; returns where each bulb hangs."""
    bulbs = []
    for pts in garland_path():
        for x, y in pts:
            L.put(x, y, "pine", 1)
        for x, y in pts[2:-1:4]:
            L.put(x, y + 1, "pine", 0)
            bulbs.append((x, y + 2))
    return bulbs


def bulb_layers(bulbs, night, solid=()):
    """Unlit glass as a plain layer, then three twinkling groups of lit bulbs."""
    off, groups = Layer(), [Layer(), Layer(), Layer()]
    for i, (x, y) in enumerate(bulbs):
        col = BULBS[i % len(BULBS)]
        off.emit(x, y, mix(col, "#000000", 0.55))
        g = groups[i % 3]
        if night:
            for dx, dy in [(-1, 0), (1, 0), (0, 1), (-1, 1), (1, 1), (0, 2)]:
                if (x + dx, y + dy) not in solid:
                    g.emit(x + dx, y + dy, mix(col, "#2a2238", 0.62))
        g.emit(x, y, mix(col, "#ffffff", 0.25) if night else col)
    return off, groups


def roof_snow(O, night, far, near):
    """A line of snow on every roof, far and near, seen through the glass."""
    x0, y0, w, h = WIN
    cap, lit = ("#59629a", "#7d87bf") if night else ("#e4eef6", "#ffffff")
    town = (far, near, "#ffd27a")
    snow = {}
    for x in range(x0 + 2, x0 + w - 2):
        for y in range(y0 + 5, y0 + h - 3):
            here = O.cells.get((x, y), (None, None))[1]
            above = O.cells.get((x, y - 1), (None, None))[1]
            if here in (far, near) and (above not in town or (here == near and above == far)):
                snow[(x, y)] = lit if x % 3 else cap
                if above not in town and x % 4 == 0:
                    snow[(x, y - 1)] = cap
    for (x, y), col in snow.items():
        O.emit(x, y, col)


def ledge_snow(night, rnd):
    """Snow piled on the outer ledge, along the bottom of the glass."""
    x0, y0, w, h = WIN
    gx0, gx1, gy1 = x0 + 4, x0 + w - 4, y0 + h - 4
    lit, shade = ("#aeb8e6", "#6f79ae") if night else ("#ffffff", "#d5e4f0")
    S = Layer()
    depth = 2
    for x in range(gx0, gx1):
        depth = max(1, min(4, depth + rnd.choice([-1, 0, 0, 1])))
        for k in range(depth):
            S.emit(x, gy1 - 1 - k, lit if k == depth - 1 else shade)
    for x in (gx0, gx1 - 1):  # drifts in the corners
        for k in range(5):
            S.emit(x, gy1 - 1 - k, lit if k == 4 else shade)
    return S


def snowfall(night, rnd, n, color, big=0):
    """Flakes over the glass, the full height of the banner, for @fall to scroll."""
    x0, y0, w, h = WIN
    F = Layer()
    for _ in range(n):
        x, y = rnd.randrange(x0 + 3, x0 + w - 3), rnd.randrange(H)
        F.emit(x, y, color)
    for _ in range(big):
        x, y = rnd.randrange(x0 + 4, x0 + w - 5), rnd.randrange(H - 1)
        for dx, dy in [(0, 0), (1, 0), (0, 1), (1, 1)]:
            F.emit(x + dx, y + dy, color if (dx, dy) != (1, 1) else mix(color, "#8fa6c8", 0.4))
    return F


BURSTS = [  # centre, size, start (% of the loop), colours: white-hot, main, dying
    ((236, 15), 1, 0, ("#fff6cf", "#ffd23f", "#b8741c")),
    ((216, 19), 0.9, 33, ("#ffe0f2", "#ff5fa8", "#8f2f66")),
    ((229, 13), 0.7, 66, ("#e2fff6", "#4fe0c0", "#2a7f86")),
]
BURST_PERIOD = "6s"


def fireworks(sky_test):
    """Every burst as seven frames (rocket, rocket, flash, three rings, embers)."""
    layers = []
    for n, ((cx, cy), k, at, (hot, main, dim)) in enumerate(BURSTS):
        rays = [(math.cos(a), math.sin(a)) for a in
                (math.radians(k * 30 + n * 11) for k in range(12))]
        frames = []

        def frame():
            F = Layer()
            frames.append(F)
            return F

        def dot(F, x, y, col):
            x, y = round(x), round(y)
            if sky_test(x, y):
                F.emit(x, y, col)

        F = frame()  # rocket, low
        for j, col in enumerate([hot, main, dim]):
            dot(F, cx, cy + 8 + j, col)
        F = frame()  # rocket, high
        for j, col in enumerate([hot, main, dim, dim]):
            dot(F, cx, cy + 3 + j, col)
        F = frame()  # flash
        dot(F, cx, cy, "#ffffff")
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            dot(F, cx + dx, cy + dy, hot)
        for dx, dy in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
            dot(F, cx + dx, cy + dy, main)
        for i, (r_tip, r_tail, drop) in enumerate([(3, 1, 0), (5.5, 3, 0), (7, 5, 1)]):
            F = frame()  # a ring of streaks, hot tips, cooling tails
            for ux, uy in rays:
                r = r_tail
                while r < r_tip:
                    dot(F, cx + ux * r * k, cy + uy * r * k + drop * r / r_tip, dim if i else main)
                    r += 0.5
                dot(F, cx + ux * r_tip * k, cy + uy * r_tip * k + drop, main if i else hot)
        F = frame()  # embers, falling and thinning
        for j, (ux, uy) in enumerate(rays):
            if j % 2 == 0:
                dot(F, cx + ux * 7.5 * k, cy + uy * 7.5 * k + 3, dim if j % 4 else main)
        bounds = [0, 5, 9, 12, 16, 21, 27, 34]
        for i, F in enumerate(frames):
            a, b = at + bounds[i], at + bounds[i + 1]
            hidden = "" if (n == 0 and i == 4) else "h"  # the one a still image shows
            layers.append((f"burst{n + 1}-{i + 1}@seq{a}-{b}-{BURST_PERIOD}{hidden}", F))
    return layers


def year_board(night):
    """The board's turn-taking: the name, then the year, each with two blinks."""
    bx, by, bw, bh = BOARD
    lit, glow = ("#ffc54d", "#3a2414") if night else ("#ffad33", "#2e1c14")
    star, star_glow = ("#ff7a8a", "#3a1820") if night else ("#ff5a6e", "#2e1418")

    def led_layer(dots, col, halo):
        le = Layer()
        for x, y in dots:
            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                if (x + dx, y + dy) not in dots:
                    le.emit(x + dx, y + dy, halo)
        for p in dots:
            le.emit(*p, col)
        return le

    def off_layer(every):
        off = Layer()
        for x, y in every:
            for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                if (x + dx, y + dy) not in every:
                    off.emit(x + dx, y + dy, "#0e0f15")
        for p in every:
            off.emit(*p, "#2b1d18")
        return off

    out = []
    name = led_letters()
    for i, dots in enumerate(name):
        out.append((f"led{i + 1}@seq{3 + i * 3}-44-14s", led_layer(dots, lit, glow)))
    every = set().union(*name)
    for n, w in enumerate(["seq30-32-14sh", "seq35-37-14sh"]):
        out.append((f"led-off{n + 1}@{w}", off_layer(every)))
    year = led_letters(YEAR, col=1)
    digits, stars = year[1:-1], year[0] | year[-1]
    for i, dots in enumerate(digits):
        out.append((f"year{i + 1}@seq{50 + i * 4}-94-14sh", led_layer(dots, lit, glow)))
    out.append(("year-stars@seq66-94-14sh", led_layer(stars, star, star_glow)))
    every = set().union(*year)
    for n, w in enumerate(["seq78-80-14sh", "seq83-85-14sh"]):
        out.append((f"year-off{n + 1}@{w}", off_layer(every)))
    return out


# ---------------------------------------------------------------- the scene


def scene(theme, board=True, newyear=False):
    rnd = random.Random(11)
    night = theme == "dark"
    glass = glass_test()
    R = Layer()
    wall(R, glass)
    shelf(R, rnd)
    clock(R, night, newyear)
    window(R)
    desk(R, rnd)
    head = lamp(R, night)
    monitor(R)
    keyboard(R)
    mug(R)
    plant(R)
    chair(R)
    if board:
        led_board(R)
    if newyear:
        ny = random.Random(2027)
        pine = tree(R, ny)
        gifts(R)
        bulbs = garland(R) + tree_bulbs(pine)
        glow = {}  # by night every bulb warms the wall a little
        for gx, gy in bulbs:
            for y in range(gy - 6, gy + 7):
                for x in range(gx - 6, gx + 7):
                    d = math.hypot(x - gx, y - gy)
                    if d < 6:
                        glow[(x, y)] = max(glow.get((x, y), 0), 0.9 * (1 - d / 6))
    cast_shadows(R, theme, head[0])
    bx, by, bw, bh = BOARD

    if night:
        lx, ly = head
        mx, my = 133, 34

        def light(x, y):
            v = 0.0
            d = math.hypot(x - lx, (y - ly) * (0.8 if y > ly else 1.6))
            v += 2.4 * max(0, 1 - d / 46) ** 1.4
            if DESK_Y <= y <= DESK_Y + 6:
                v += 1.2 * max(0, 1 - abs(x - lx - 4) / 30)
            v += 1.1 * max(0, 1 - math.hypot(x - mx, y - my) / 34)
            if newyear:
                v += glow.get((x, y), 0)
            if board:
                dx = max(bx - x, 0, x - (bx + bw))
                dy = max(by - y, 0, y - (by + bh))
                v += 1.0 * max(0, 1 - math.hypot(dx, dy) / 8)
            return v - 0.15
    else:
        x0, y0, w, h = WIN

        def light(x, y):
            v = 0.0
            # the window's light on the wall, cut by the crossbars
            u, vv = x + (y - 20) * 0.9 - 150, y - 22
            if 0 <= u < 40 and 0 <= vv < 32 and not (18 <= u < 21 or 14 <= vv < 16):
                v += 1.0
            return v

    room = render(R, theme, light)
    if os.path.exists(BORROWED):
        borrow(room, R, theme, light)
    O, lights = outside(theme, rnd)
    if newyear:
        far, near = ("#1a1f42", "#141834") if night else ("#a9c2d6", "#86a3bb")
        town = {p for p, (_, c) in O.cells.items() if c in (far, near, "#ffd27a", "#fff3c4")}  # and the moon
        x0, y0, w, h = WIN
        sky_test = lambda x, y: (x, y) not in town  # noqa: E731
        roof_snow(O, night, far, near)
    layers = [("outside", render(O, theme, lambda x, y: 0))]

    if night:
        for n in range(3):
            st = Layer()
            for _ in range(5):
                x, y = rnd.randrange(201, 247), rnd.randrange(10, 22)
                st.emit(x, y, rnd.choice(["#ffffff", "#fff3b0", "#b9c7ff"]))
            layers.append((f"stars{n + 1}@twinkle{n + 1}", render(st, theme, lambda x, y: 0)))
        tw = Layer()
        for xx, yy in lights[::3]:
            tw.emit(xx, yy, "#141834")
        layers.append(("city-lights@flicker", render(tw, theme, lambda x, y: 0)))
    else:
        cl = Layer()
        for cx in range(10, W, 46):
            cy = 15 + (cx // 46) % 3 * 3
            for dx, dy, r in [(-4, 1, 3), (0, -1, 4), (4, 1, 3)]:
                for y in range(int(cy + dy - r), int(cy + dy + r + 1)):
                    for x in range(int(cx + dx - r), int(cx + dx + r + 1)):
                        if (x - cx - dx) ** 2 + (y - cy - dy) ** 2 <= r * r and y <= cy + 2:
                            cl.emit(x, y, "#ffffff" if y < cy + 2 else "#dceefa")
        layers.append(("clouds@drift", render(cl, theme, lambda x, y: 0)))

    if newyear:
        flat = lambda L: render(L, theme, lambda x, y: 0)  # noqa: E731
        if night:
            layers += [(n, flat(F)) for n, F in fireworks(sky_test)]
        far_c, near_c = ("#7f8bc0", "#d4dcff") if night else ("#e3eff9", "#ffffff")
        few = 0.6 if night else 1  # thinner by night, so the fireworks read
        layers.append(("snow-far@fall26", flat(snowfall(night, ny, round(70 * few), far_c))))
        layers.append(("snow-near@fall13", flat(snowfall(night, ny, round(22 * few), near_c, big=3 if night else 5))))
        layers.append(("ledge-snow", flat(ledge_snow(night, ny))))

    gl = Layer()  # reflections on the glass
    x0, y0, w, h = WIN
    for i in range(7):
        for (sx, sy) in [(x0 + 8, y0 + 18), (x0 + 34, y0 + 32)]:
            gl.emit(sx + i, sy - i, "#e9f6ff" if not night else "#2d3468")
            if i < 5:
                gl.emit(sx + i + 2, sy - i, "#e9f6ff" if not night else "#2d3468")
    layers.append(("glass", render(gl, theme, lambda x, y: 0)))
    layers.append(("room", room))

    if newyear:
        solid = {p for p, (m, _) in R.cells.items() if m != "wall"}
        off, groups = bulb_layers(bulbs, night, solid)
        star = Layer()
        pts = tree_star()
        core, rim, halo = ("#fff1a6", "#ffc93d", "#4a3a28") if night else ("#ffe066", "#e0a020", None)
        if halo:
            for x, y in outline_of(pts):
                if (x, y) not in solid:
                    star.emit(x, y, halo)
        for x, y in pts:
            star.emit(x, y, core if (x - TREE_C, y) in [(0, 23), (0, 24), (0, 25), (-1, 24), (1, 24)] else rim)
        layers.append(("bulbs-off", flat(off)))
        layers.append(("star", flat(star)))
        for i, g in enumerate(groups):
            layers.append((f"bulbs{i + 1}@twinkle{i + 1}", flat(g)))

    E, cur = screen(theme)
    layers.append(("screen", render(E, theme, lambda x, y: 0)))
    layers.append(("cursor@cursor", render(cur, theme, lambda x, y: 0)))

    if board and newyear:
        layers += [(n, render(L, theme, lambda x, y: 0)) for n, L in year_board(night)]
    elif board:
        lit, glow = ("#ffc54d", "#3a2414") if night else ("#ffad33", "#2e1c14")
        letters = led_letters()
        for i, dots in enumerate(letters):
            le = Layer()
            for x, y in dots:
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    if (x + dx, y + dy) not in dots:
                        le.emit(x + dx, y + dy, glow)
            for p in dots:
                le.emit(*p, lit)
            layers.append((f"led{i + 1}@seq{4 + i * 4}-100-10s", render(le, theme, lambda x, y: 0)))
        every = set().union(*letters)
        for n, window_ in enumerate(["seq50-53-10sh", "seq56-59-10sh"]):
            off = Layer()
            for x, y in every:
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    if (x + dx, y + dy) not in every:
                        off.emit(x + dx, y + dy, "#0e0f15")
            for p in every:
                off.emit(*p, "#2b1d18")
            layers.append((f"led-off{n + 1}@{window_}", render(off, theme, lambda x, y: 0)))

    for i, phase in enumerate(["seq0-33-2s", "seq33-66-2sh", "seq66-100-2sh"]):
        st = Layer()
        for k in range(4):
            y = 43 - k * 3
            x = 169 + [0, 1, 0, -1][(k + i) % 4]
            st.emit(x, y, "#ffffff" if not night else "#59608a")
            st.emit(x + 1, y - 1, "#ffffff" if not night else "#59608a")
        layers.append((f"steam{i + 1}@{phase}", render(st, theme, lambda x, y: 0)))
    return W, H, layers
