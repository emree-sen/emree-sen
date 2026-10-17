"""A tiny pixel-art toolkit: an RGBA canvas, two bitmap fonts and an SVG writer.

Colors are '#rrggbb' strings; None is transparent.
"""

from PIL import Image


class Canvas:
    def __init__(self, w, h, fill=None):
        self.w, self.h = w, h
        self.px = [[fill] * w for _ in range(h)]

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            self.px[y][x] = c

    def get(self, x, y):
        if 0 <= x < self.w and 0 <= y < self.h:
            return self.px[y][x]
        return None

    def rect(self, x, y, w, h, c):
        for yy in range(y, y + h):
            for xx in range(x, x + w):
                self.set(xx, yy, c)

    def disc(self, cx, cy, r, c):
        for yy in range(int(cy - r - 1), int(cy + r + 2)):
            for xx in range(int(cx - r - 1), int(cx + r + 2)):
                if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                    self.set(xx, yy, c)

    def blit(self, other, x, y):
        for yy in range(other.h):
            for xx in range(other.w):
                c = other.px[yy][xx]
                if c is not None:
                    self.set(x + xx, y + yy, c)

    def stamp(self, mask, x, y, c):
        """Paint every (mx, my) of a mask (set of points) at offset x, y."""
        for mx, my in mask:
            self.set(x + mx, y + my, c)

    def to_image(self):
        im = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        for y, row in enumerate(self.px):
            for x, c in enumerate(row):
                if c is not None:
                    im.putpixel((x, y), (*hex_rgb(c), 255))
        return im

    @classmethod
    def from_image(cls, im):
        im = im.convert("RGBA")
        cv = cls(*im.size)
        for y in range(im.size[1]):
            for x in range(im.size[0]):
                r, g, b, a = im.getpixel((x, y))
                if a >= 128:
                    cv.px[y][x] = "#%02x%02x%02x" % (r, g, b)
        return cv

    def is_empty(self):
        return all(c is None for row in self.px for c in row)


def hex_rgb(c):
    return int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)


# ---------------------------------------------------------------- masks


def mask_from_rows(rows, on="#"):
    return {(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch == on}


def mask_size(mask):
    if not mask:
        return 0, 0
    return max(x for x, _ in mask) + 1, max(y for _, y in mask) + 1


def outline(mask, diagonal=True):
    """The ring of points around a mask."""
    steps = [(-1, 0), (1, 0), (0, -1), (0, 1)]
    if diagonal:
        steps += [(-1, -1), (1, -1), (-1, 1), (1, 1)]
    ring = set()
    for x, y in mask:
        for dx, dy in steps:
            p = (x + dx, y + dy)
            if p not in mask:
                ring.add(p)
    return ring


def scale2x(mask):
    """EPX / Scale2x: doubles a mask and rounds its diagonals."""
    out = set()
    if not mask:
        return out
    xs = [x for x, _ in mask]
    ys = [y for _, y in mask]
    for y in range(min(ys) - 1, max(ys) + 2):
        for x in range(min(xs) - 1, max(xs) + 2):
            p = (x, y) in mask
            a = (x, y - 1) in mask
            b = (x + 1, y) in mask
            c = (x - 1, y) in mask
            d = (x, y + 1) in mask
            e = [p, p, p, p]
            if c == a and c != d and a != b:
                e[0] = a
            if a == b and a != c and b != d:
                e[1] = b
            if d == c and d != b and c != a:
                e[2] = c
            if b == d and b != a and d != c:
                e[3] = d
            for i, (dx, dy) in enumerate([(0, 0), (1, 0), (0, 1), (1, 1)]):
                if e[i]:
                    out.add((2 * x + dx, 2 * y + dy))
    return out


# ---------------------------------------------------------------- fonts

# 5x7 capitals. Rows below the baseline (7, 8) hold cedillas.
SMALL = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."],
    "D": ["####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": ["###", ".#.", ".#.", ".#.", ".#.", ".#.", "###"],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "Ş": [".####", "#....", "#....", ".###.", "....#", "....#", "####.", "..#..", ".#..."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "#.#.#", ".#.#."],
    "X": ["#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    "0": [".###.", "#...#", "#..##", "#.#.#", "##..#", "#...#", ".###."],
    "1": ["..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "2": [".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"],
    "3": ["#####", "...#.", "..#..", "...#.", "....#", "#...#", ".###."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "5": ["#####", "#....", "####.", "....#", "....#", "#...#", ".###."],
    "6": ["..##.", ".#...", "#....", "####.", "#...#", "#...#", ".###."],
    "7": ["#####", "....#", "...#.", "..#..", ".#...", ".#...", ".#..."],
    "8": [".###.", "#...#", "#...#", ".###.", "#...#", "#...#", ".###."],
    "9": [".###.", "#...#", "#...#", ".####", "....#", "...#.", ".##.."],
    ".": [".", ".", ".", ".", ".", ".", "#"],
    ",": ["..", "..", "..", "..", "..", ".#", "#."],
    ":": [".", ".", "#", ".", ".", "#", "."],
    "·": [".", ".", ".", "#", ".", ".", "."],
    "-": ["....", "....", "....", "####", "....", "....", "...."],
    "+": [".....", "..#..", "..#..", "#####", "..#..", "..#..", "....."],
    "/": ["....#", "....#", "...#.", "..#..", ".#...", "#....", "#...."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    "!": ["#", "#", "#", "#", "#", ".", "#"],
    "'": ["#", "#", ".", ".", ".", ".", "."],
    "_": [".....", ".....", ".....", ".....", ".....", ".....", "#####"],
    "▶": ["#...", "##..", "###.", "####", "###.", "##..", "#..."],
    "●": [".....", ".###.", "#####", "#####", "#####", ".###.", "....."],
    ">": ["#....", ".#...", "..#..", "...#.", "..#..", ".#...", "#...."],
    "(": ["..#", ".#.", "#..", "#..", "#..", ".#.", "..#"],
    ")": ["#..", ".#.", "..#", "..#", "..#", ".#.", "#.."],
    "%": ["##...", "##..#", "...#.", "..#..", ".#...", "#..##", "...##"],
    " ": ["..", "..", "..", "..", "..", "..", ".."],
}

_GLYPHS = {}


def glyph(ch, size=1):
    """A glyph mask: size 1 = 5x7, size 2 = Scale2x, size 3 = Scale2x twice."""
    key = (ch, size)
    if key not in _GLYPHS:
        m = mask_from_rows(SMALL[ch])
        for _ in range(size - 1):
            m = scale2x(m)
        _GLYPHS[key] = m
    return _GLYPHS[key]


def glyph_width(ch, size=1):
    rows = SMALL[ch]
    return len(rows[0]) * 2 ** (size - 1)


def text_mask(s, size=1, spacing=None):
    """Lay out a string; returns (mask, width)."""
    if spacing is None:
        spacing = 2 ** (size - 1)
    mask, x = set(), 0
    for i, ch in enumerate(s):
        mask |= {(x + gx, gy) for gx, gy in glyph(ch, size)}
        x += glyph_width(ch, size) + (spacing if i < len(s) - 1 else 0)
    return mask, x


def text(cv, s, x, y, color, size=1, spacing=None, shadow=None):
    m, w = text_mask(s, size, spacing)
    if shadow:
        cv.stamp(m, x + 1, y + 1, shadow)
    cv.stamp(m, x, y, color)
    return w


# ---------------------------------------------------------------- SVG


def _rects(cells):
    """Greedy: horizontal runs, then runs stacked with the same span."""
    rows = {}
    for x, y in cells:
        rows.setdefault(y, []).append(x)
    runs = []
    for y in sorted(rows):
        xs = sorted(rows[y])
        start = prev = xs[0]
        for x in xs[1:]:
            if x != prev + 1:
                runs.append((y, start, prev + 1))
                start = x
            prev = x
        runs.append((y, start, prev + 1))
    open_, done = {}, []
    for y, x0, x1 in runs:
        r = open_.get((x0, x1))
        if r and r[1] == y:
            r[1] = y + 1
        else:
            if r:
                done.append((x0, r[0], x1 - x0, r[1] - r[0]))
            open_[(x0, x1)] = [y, y + 1]
    for (x0, x1), (y0, y1) in open_.items():
        done.append((x0, y0, x1 - x0, y1 - y0))
    return done


def svg_paths(cv):
    by_color = {}
    for y, row in enumerate(cv.px):
        for x, c in enumerate(row):
            if c is not None:
                by_color.setdefault(c, []).append((x, y))
    out = []
    for c in sorted(by_color, key=lambda k: -len(by_color[k])):
        d = "".join(f"M{x} {y}h{w}v{h}h-{w}z" for x, y, w, h in _rects(by_color[c]))
        out.append(f'<path fill="{c}" d="{d}"/>')
    return "".join(out)
