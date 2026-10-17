"""Draws the first version of every scene into art/<scene>.aseprite.

This is a one-off generator: after it has run, the .aseprite files are the
source and are edited by hand. Running it again overwrites them, so it asks
for --force.

Each scene is a list of layers, bottom to top. A layer whose name has an
'@' is animated by build.py ("clouds@drift", "blink@blink").
"""

import math
import os
import random
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
from pixel import (  # noqa: E402
    SMALL,
    Canvas,
    mask_from_rows,
    outline,
    scale2x,
    text,
    text_mask,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "art")
ASEPRITE = os.environ.get(
    "ASEPRITE",
    os.path.expanduser(
        "~/Library/Application Support/Steam/steamapps/common/Aseprite/"
        "Aseprite.app/Contents/MacOS/aseprite"
    ),
)

INK = "#3d3028"  # Vickie's outline brown
CREAM = "#f4efe6"  # Hazne's paper
BURGUNDY = "#8b3a3a"  # Hazne's mark
HOODIE = ["#fff1b8", "#ffd84a", "#fbbf24", "#f59e0b", "#d48400"]

THEMES = {
    "light": dict(
        sky=["#62bdf2", "#7fcbf6", "#9dd8f9", "#bde6fc", "#dcf3fe"],
        far="#a3d6c4", far_hi="#c2e6d6",
        near="#74c283", near_hi="#94d690",
        grass="#57ad5f", grass_hi="#8ad86f", grass_dk="#3f8f4f",
        soil="#b9804c", soil_dk="#93613a", soil_lt="#d39a62",
        text=INK, logo_shadow="#3f7fb8", hazne_in=None,
        tree="#4f9e5a", tree_hi="#74c27a", trunk="#7a5236", stone="#e3d6bd", stone_dk="#bba98a",
    ),
    "dark": dict(
        sky=["#0d0e2b", "#141541", "#1c1b52", "#252262", "#30296f"],
        far="#262c5c", far_hi="#323a70",
        near="#1b3045", near_hi="#25405a",
        grass="#244c3f", grass_hi="#336a52", grass_dk="#1a3a31",
        soil="#33262d", soil_dk="#251b22", soil_lt="#45343c",
        text=CREAM, logo_shadow="#05061a", hazne_in="#ffe2a6",
        tree="#1d3a3f", tree_hi="#27504f", trunk="#2a1f24", stone="#4a4a5e", stone_dk="#34344a",
    ),
}

# ---------------------------------------------------------------- helpers


def hero_mask(s):
    """The logotype: 5x7 capitals made bold, then Scale2x twice."""
    bold_override = {
        "M": ["##...##", "###.###", "#######", "##.#.##", "##...##", "##...##", "##...##"],
        "N": ["##...##", "###..##", "####.##", "##.####", "##..###", "##...##", "##...##"],
    }
    mask, x = set(), 0
    for ch in s:
        if ch == " ":
            x += 10
            continue
        if ch in bold_override:
            g = mask_from_rows(bold_override[ch])
        else:
            g = mask_from_rows(SMALL[ch])
            g |= {(gx + 1, gy) for gx, gy in g}
        g = scale2x(scale2x(g))
        mask |= {(gx + x, gy) for gx, gy in g}
        x += max(gx for gx, _ in g) + 1 + 4
    return mask, x - 4


def paint_logo(cv, s, x, y, shadow):
    m, w = hero_mask(s)
    ring1 = outline(m)
    ring2 = outline(m | ring1)
    body = m | ring1 | ring2
    cv.stamp({(a + 2, b + 2) for a, b in body}, x, y, shadow)
    cv.stamp(ring1 | ring2, x, y, INK)
    for a, b in m:
        band = HOODIE[0] if b < 2 else HOODIE[1] if b < 10 else HOODIE[2] if b < 20 else HOODIE[3]
        cv.set(x + a, y + b, band)
    return w


def terrain(base, waves, x):
    return int(round(base + sum(a * math.sin(x * f + p) for a, f, p in waves)))


def load_vickie():
    from PIL import Image

    return Canvas.from_image(Image.open(os.path.join(ART, "vickie64.png")))


# Eye boxes in vickie64.png (x0, x1 inclusive, rows 16..23).
EYES = [(22, 29), (34, 41)]


def vickie_blink(sprite):
    """The closed-eye overlay for vickie64.png, same size as the sprite."""
    over = Canvas(sprite.w, sprite.h)
    dark = {"#3d3028", "#ffffff"}
    for x0, x1 in EYES:
        for y in range(16, 24):
            xs = [x for x in range(x0, x1 + 1) if sprite.get(x, y) in dark]
            if not xs:
                continue
            a, b = min(xs), max(xs)
            left, right = sprite.get(a - 1, y), sprite.get(b + 1, y)
            for x in range(a, b + 1):
                over.set(x, y, left if x <= (a + b) / 2 else right)
        for x in range(x0, x1 + 1):
            over.set(x, 20, INK)
        for x in range(x0 + 1, x1):
            over.set(x, 21, INK)
    return over


def hazne_arch(R, T, leg, base_extra, inside=None, outline_c="#4a1d1d", mono=False):
    """The Hazne mark (arac/logo/isaret.svg) redrawn on the pixel grid.

    R is the arch's outer radius, T its thickness, leg the straight part
    below the curve. Three books stand on the base; the third leans right
    until it rests on the arch, as in the logo. inside fills the opening.
    """
    W = 2 * R + 2 * base_extra + 2
    H = 1 + R + leg + 3 + 1
    cx, cy = W / 2, 1 + R
    yb = cy + leg
    inner = R - T
    kind = {}
    for y in range(H):
        for x in range(W):
            dx, dy = x + 0.5 - cx, y + 0.5 - cy
            k = None
            if yb <= y < yb + 3 and abs(dx) < R + base_extra:
                k = "base"
            elif 0 < y < yb:
                d = math.hypot(dx, dy) if dy < 0 else abs(dx)
                if inner <= d < R:
                    k = "arch"
                elif d < inner:
                    k = "in"
            if k:
                kind[(x, y)] = k
    bw = max(4, round(inner * 2 * 0.22))
    gap = max(1, round(bw / 3))
    x0 = int(cx - inner) + max(1, round(inner * 0.2))
    heights = [round((inner + leg) * f) for f in (0.6, 0.71, 0.555)]
    lean = 2 if R < 18 else max(2, round(bw * 0.6))
    for i, bh in enumerate(heights):
        bx = x0 + i * (bw + gap)
        for r in range(bh):
            shift = (r * lean) // bh if i == 2 else 0
            for xx in range(bx + shift, bx + shift + bw):
                if kind.get((xx, yb - 1 - r)) == "in":
                    kind[(xx, yb - 1 - r)] = ("book", i, xx - bx - shift, bh - 1 - r)
    cv = Canvas(W, H)
    solid = {p for p, k in kind.items() if k != "in"}
    if inside:
        for p, k in kind.items():
            if k == "in":
                cv.set(*p, inside)
    if outline_c and not mono:
        for p in outline(solid, diagonal=False):
            cv.set(*p, outline_c)
    for (x, y), k in kind.items():
        if k == "in":
            continue
        if mono:
            cv.set(x, y, BURGUNDY)
            continue
        if k == "base":
            cv.set(x, y, BURGUNDY if (x, y - 1) not in solid else "#6f2d2d")
        elif k == "arch":
            outer_left = (x - 1, y) not in kind and x < cx
            inner_right = kind.get((x - 1, y)) == "in" or (isinstance(kind.get((x - 1, y)), tuple))
            cv.set(x, y, "#a9504a" if outer_left else "#6f2d2d" if inner_right and x > cx else BURGUNDY)
        else:
            _, i, col, row = k
            c = ["#8b3a3a", "#a9504a", "#7a3232"][i]
            if col == 0:
                c = "#c56b5f"
            if row == 3:
                c = CREAM
            cv.set(x, y, c)
    if outline_c and not mono:
        for (x, y), k in kind.items():
            if isinstance(k, tuple) and (kind.get((x + 1, y)) == "in" or kind.get((x - 1, y)) == "in"
                                         or kind.get((x, y - 1)) == "in"):
                cv.set(x, y, outline_c)
    return cv


# ---------------------------------------------------------------- banner

BW, BH = 400, 128
GROUND = 102


def banner(theme):
    t = THEMES[theme]
    rnd = random.Random(7)
    layers = []

    # sky: five bands with a dithered seam
    sky = Canvas(BW, BH)
    bounds = [0, 20, 40, 58, 76, BH]
    for i in range(5):
        for y in range(bounds[i], bounds[i + 1]):
            for x in range(BW):
                c = t["sky"][i]
                if i < 4:
                    nxt = t["sky"][i + 1]
                    if y == bounds[i + 1] - 1 and (x + y) % 2 == 0:
                        c = nxt
                    if y == bounds[i + 1] - 2 and x % 4 == (y % 4):
                        c = nxt
                sky.set(x, y, c)
    layers.append(("sky", sky))

    # sun or moon
    orb = Canvas(BW, BH)
    if theme == "light":
        orb.disc(358, 22, 9.5, "#ffe680")
        orb.disc(358, 22, 7.5, "#fff3b0")
        orb.disc(356, 20, 3, "#fffbe0")
    else:
        moon = Canvas(BW, BH)
        moon.disc(358, 22, 9.5, "#fff3c4")
        for y in range(BH):
            for x in range(BW):
                if moon.get(x, y) and (x - 363) ** 2 + (y - 18) ** 2 > 8.5**2:
                    orb.set(x, y, "#fff3c4")
        for x, y in [(352, 27), (351, 18), (354, 23)]:
            orb.set(x, y, "#e6d79a")
    layers.append(("sun" if theme == "light" else "moon", orb))

    if theme == "light":
        clouds = Canvas(BW, BH)
        for cx, cy, size in [(48, 16, 1.0), (150, 10, 0.8), (246, 30, 1.1), (318, 12, 0.7)]:
            blobs = [(-11, 2, 6), (-4, -2, 8), (5, -1, 7), (12, 2, 5), (0, 3, 6)]
            cell = Canvas(BW, BH)
            for dx, dy, r in blobs:
                cell.disc(cx + dx * size, cy + dy * size, r * size, "#ffffff")
            for y in range(BH):
                for x in range(BW):
                    if cell.get(x, y):
                        flat = y >= cy + 4 * size
                        if flat and y > cy + 6 * size:
                            continue
                        shade = cell.get(x, y + 2) is None or flat
                        clouds.set(x, y, "#d7ecf8" if shade else "#ffffff")
        layers.append(("clouds@drift", clouds))
    else:
        for n, group in enumerate(["stars1@twinkle1", "stars2@twinkle2", "stars3@twinkle3"]):
            st = Canvas(BW, BH)
            for _ in range(16):
                x, y = rnd.randrange(4, BW - 4), rnd.randrange(3, 74)
                if (x - 358) ** 2 + (y - 22) ** 2 < 16**2:
                    continue
                c = rnd.choice(["#ffffff", "#fff3b0", "#b9c7ff"])
                st.set(x, y, c)
                if rnd.random() < 0.2:
                    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                        st.set(x + dx, y + dy, "#8a90d8")
            layers.append((group, st))

    # far and near hills
    hills = Canvas(BW, BH)
    far = [(5, 0.035, 1.2), (3, 0.09, 0.3), (2, 0.21, 2.0)]
    near = [(4, 0.05, 2.4), (2, 0.13, 0.7)]
    for x in range(BW):
        lift = 8 * max(0, 1 - abs(x - 200) / 120)  # keep the middle low for the text
        top_far = terrain(80, far, x) + int(lift)
        top_near = terrain(93, near, x) + int(lift * 0.4)
        for y in range(top_far, GROUND):
            hills.set(x, y, t["far_hi"] if y == top_far else t["far"])
        for y in range(top_near, GROUND):
            hills.set(x, y, t["near_hi"] if y == top_near else t["near"])
    for tx, ty, r in [(92, 0, 5), (104, 2, 4), (286, 1, 4), (300, -1, 5)]:
        top = terrain(93, near, tx) + int(8 * max(0, 1 - abs(tx - 200) / 120) * 0.4)
        base = top + 2 + ty
        for y in range(base - 3, base + 1):
            hills.set(tx, y, t["trunk"])
        tree = Canvas(BW, BH)
        tree.disc(tx + 0.5, base - 3 - r, r, t["tree"])
        tree.disc(tx - 0.5, base - 4 - r, r - 1.5, t["tree_hi"])
        for y in range(BH):
            for x in range(BW):
                if tree.get(x, y):
                    hills.set(x, y, tree.get(x, y))
    layers.append(("hills", hills))

    # ground: grass on top of soil
    ground = Canvas(BW, BH)
    for x in range(BW):
        grass_end = GROUND + 5 + (1 if x % 7 in (2, 3) else 0) + (1 if x % 13 == 5 else 0)
        for y in range(GROUND, BH):
            if y == GROUND:
                c = t["grass_hi"]
            elif y < grass_end:
                c = t["grass"]
            elif y == grass_end:
                c = t["grass_dk"]
            else:
                c = t["soil"]
                if (y - grass_end) % 9 == 4 and (x // 3 + y) % 5 != 0:
                    c = t["soil_dk"]
            ground.set(x, y, c)
        if rnd.random() < 0.18:  # tufts
            ground.set(x, GROUND - 1, t["grass_hi"])
            if rnd.random() < 0.4:
                ground.set(x, GROUND - 2, t["grass_hi"])
    for _ in range(40):  # pebbles
        x, y = rnd.randrange(BW), rnd.randrange(GROUND + 9, BH - 1)
        ground.set(x, y, t["soil_lt"])
        ground.set(x + 1, y, t["soil_lt"])
        ground.set(x, y + 1, t["soil_dk"])
    for fx in [10, 86, 104, 140, 176, 228, 262, 290, 302, 392]:  # flowers
        petal = rnd.choice(["#f9b2bf", "#ffffff", "#ffd84a"])
        ground.set(fx, GROUND - 1, t["grass_dk"])
        for dx, dy in [(-1, -3), (1, -3), (0, -4), (0, -2)]:
            ground.set(fx + dx, GROUND + dy, petal)
        ground.set(fx, GROUND - 3, "#f59e0b")
    for sx in range(84, 326, 16):  # stepping stones from Vickie to Hazne
        y = GROUND + 2 + (sx // 16) % 2
        for dx in range(5):
            ground.set(sx + dx, y, t["stone"])
        for dx in range(1, 4):
            ground.set(sx + dx, y + 1, t["stone_dk"])
    layers.append(("ground", ground))

    # Hazne: the arch, standing on the grass
    hz = hazne_arch(20, 6, 24, 4, inside=t["hazne_in"])
    hzx, hzy = 330, GROUND + 2 - hz.h
    world = Canvas(BW, BH)
    world.blit(hz, hzx, hzy)
    layers.append(("hazne", world))
    if theme == "dark":
        glow = Canvas(BW, BH)
        for y in range(hz.h):
            for x in range(hz.w):
                if hz.get(x, y) == t["hazne_in"]:
                    glow.set(hzx + x, hzy + y, "#ffd27a")
        layers.append(("hazne-glow@flicker", glow))

    # Vickie, with a soft shadow at her feet
    sprite = load_vickie()
    vx, vy = 20, GROUND + 1 - 59
    v = Canvas(BW, BH)
    for x in range(vx + 13, vx + 52):
        v.set(x, GROUND + 1, t["grass_dk"])
    for x in range(vx + 16, vx + 49):
        v.set(x, GROUND + 2, t["grass_dk"])
    v.blit(sprite, vx, vy)
    layers.append(("vickie", v))
    blink = Canvas(BW, BH)
    blink.blit(vickie_blink(sprite), vx, vy)
    layers.append(("vickie-blink@blink", blink))

    if theme == "dark":
        for n, spots in enumerate([[(96, 88), (300, 80), (388, 92)], [(112, 96), (286, 94), (16, 84)]]):
            ff = Canvas(BW, BH)
            for x, y in spots:
                ff.set(x, y, "#fff1a8")
                ff.set(x + 1, y, "#c9e86b")
            layers.append((f"fireflies{n + 1}@twinkle{n + 1}", ff))

    # logotype and tagline
    logo = Canvas(BW, BH)
    _, lw = hero_mask("EMRE ŞEN")
    paint_logo(logo, "EMRE ŞEN", (BW - lw) // 2, 16, t["logo_shadow"])
    layers.append(("logo", logo))

    tag = Canvas(BW, BH)
    line = "I BUILD TOOLS FOR LEARNING"
    _, tw = text_mask(line)
    tx = (BW - tw - 8) // 2
    text(tag, line, tx, 64, t["text"])
    layers.append(("tagline", tag))
    cur = Canvas(BW, BH)
    text(cur, "_", tx + tw + 3, 64, t["text"])
    layers.append(("cursor@cursor", cur))
    return BW, BH, layers


# ---------------------------------------------------------------- panels

PW = 400

PANEL_THEME = {
    "light": dict(bg="#fffaf0", edge=INK, hi="#ffffff", lo="#efe3c8", shadow="#d9cfbd",
                  text=INK, sub="#6b5a4d", chip="#f3ead8", chip_edge="#d6c7a8"),
    "dark": dict(bg="#1d1a24", edge="#4b4560", hi="#2b2735", lo="#141219", shadow="#06070b",
                 text=CREAM, sub="#b3a9c4", chip="#2a2634", chip_edge="#433d55"),
}


def frame(cv, w, h, p, dashed=False):
    """A pixel panel: cut corners, bevel, 2 px drop shadow."""
    def inside(x, y):
        if x < 0 or y < 0 or x >= w or y >= h:
            return False
        cut = [(0, 0), (1, 0), (0, 1), (w - 1, 0), (w - 2, 0), (w - 1, 1),
               (0, h - 1), (1, h - 1), (0, h - 2), (w - 1, h - 1), (w - 2, h - 1), (w - 1, h - 2)]
        return (x, y) not in cut

    area = {(x, y) for y in range(h) for x in range(w) if inside(x, y)}
    edge = {(x, y) for x, y in area if any(not inside(x + dx, y + dy) for dx, dy in
                                            [(-1, 0), (1, 0), (0, -1), (0, 1)])}
    if dashed:
        for x, y in edge:
            if (x + y) // 3 % 2 == 0:
                cv.set(x, y, p["edge"])
        return
    for x, y in area:
        cv.set(x + 2, y + 2, p["shadow"])
    for x, y in area:
        cv.set(x, y, p["bg"])
    for x, y in area - edge:
        if (x - 1, y) in edge or (x, y - 1) in edge:
            cv.set(x, y, p["hi"])
        elif (x + 1, y) in edge or (x, y + 1) in edge:
            cv.set(x, y, p["lo"])
    for x, y in edge:
        cv.set(x, y, p["edge"])


def chip(cv, label, x, y, p, dot=None):
    _, w = text_mask(label)
    pad = 4
    extra = 8 if dot else 0
    cw = w + pad * 2 + extra
    for yy in range(y, y + 13):
        for xx in range(x, x + cw):
            corner = (xx in (x, x + cw - 1)) and (yy in (y, y + 12))
            if corner:
                continue
            border = xx in (x, x + cw - 1) or yy in (y, y + 12)
            cv.set(xx, yy, p["chip_edge"] if border else p["chip"])
    if dot:
        for dy, row in enumerate([".##.", "####", "####", ".##."]):
            for dx, ch in enumerate(row):
                if ch == "#":
                    cv.set(x + pad + dx, y + 4 + dy, dot)
    text(cv, label, x + pad + extra, y + 3, p["sub"])
    return cw


def button(cv, label, x, y, w, fill, ink, hi, lo, edge):
    h = 22
    for yy in range(y, y + h):
        for xx in range(x, x + w):
            if (xx in (x, x + w - 1)) and (yy in (y, y + h - 1)):
                continue
            c = fill
            if xx in (x, x + w - 1) or yy in (y, y + h - 1):
                c = edge
            elif yy == y + 1:
                c = hi
            elif yy >= y + h - 3:
                c = lo
            cv.set(xx, yy, c)
    _, tw = text_mask(label)
    tx = x + (w - tw - 8) // 2
    text(cv, label, tx, y + 7, ink)
    return tx + tw + 4, y + 7


def project_panel(theme, name):
    p = PANEL_THEME[theme]
    H = 66
    base = Canvas(PW + 2, H + 2)
    frame(base, PW, H, p)
    layers = [("panel", base)]

    art = Canvas(PW + 2, H + 2)
    tx0, ty0, ts = 8, 8, 50
    if name == "vickie":
        tile_bg, tile_edge = "#fbbf24", INK
    else:
        tile_bg, tile_edge = CREAM, "#c9b9a0" if theme == "light" else "#6b5a4d"
    for y in range(ty0, ty0 + ts):
        for x in range(tx0, tx0 + ts):
            edge = x in (tx0, tx0 + ts - 1) or y in (ty0, ty0 + ts - 1)
            if edge and (x in (tx0, tx0 + ts - 1)) and (y in (ty0, ty0 + ts - 1)):
                continue
            art.set(x, y, tile_edge if edge else tile_bg)
    if name == "vickie":
        sprite = load_vickie()
        for y in range(ts - 2):
            for x in range(ts - 2):
                c = sprite.get(x + 9, y - 2)
                if c:
                    art.set(tx0 + 1 + x, ty0 + 1 + y, c)
    else:
        mark = hazne_arch(15, 4, 14, 3, mono=True)
        art.blit(mark, tx0 + (ts - mark.w) // 2, ty0 + (ts - mark.h) // 2 + 1)
    layers.append(("icon", art))

    copy = {
        "vickie": ("VICKIE", "LEARN CODING AND AI BY PLAYING.",
                   [("LIVE", "#3fb950"), ("IOS · ANDROID", None), ("EN · TR", None)],
                   "PLAY", "#fbbf24", INK, "#ffe27a", "#d48400"),
        "hazne": ("HAZNE", "A VAULT FOR READING AND LEARNING.",
                  [("FREE", "#3fb950"), ("MACOS · WINDOWS · LINUX", None), ("EN · TR", None)],
                  "OPEN", BURGUNDY, CREAM, "#a9504a", "#6f2d2d"),
    }[name]
    title, sub, chips, cta, bfill, bink, bhi, blo = copy
    words = Canvas(PW + 2, H + 2)
    accent = "#fbbf24" if name == "vickie" else ("#c9877c" if theme == "light" else BURGUNDY)
    m, _ = text_mask(title, size=2)
    words.stamp({(x + 1, y + 1) for x, y in m}, 68, 9, accent)
    words.stamp(m, 68, 9, p["text"])
    text(words, sub, 68, 29, p["sub"])
    cx = 68
    for label, dot in chips:
        cx += chip(words, label, cx, 42, p, dot) + 4
    layers.append(("text", words))

    btn = Canvas(PW + 2, H + 2)
    arrow_x, arrow_y = button(btn, cta, PW - 72, (H - 22) // 2, 62, bfill, bink, bhi, blo, INK)
    layers.append(("button", btn))
    arrow = Canvas(PW + 2, H + 2)
    text(arrow, "▶", arrow_x, arrow_y, bink)
    layers.append(("arrow@cursor", arrow))
    return PW + 2, H + 2, layers


def next_panel(theme):
    p = PANEL_THEME[theme]
    H = 40
    dash = dict(p, edge="#c8bca8" if theme == "light" else "#3e3850")
    base = Canvas(PW + 2, H + 2)
    frame(base, PW, H, dash, dashed=True)
    m, w = text_mask("?", size=2)
    text_c = "#a99b86" if theme == "light" else "#6f6688"
    base.stamp(m, 14, 13, text_c)
    words = Canvas(PW + 2, H + 2)
    text(words, "NEXT WORLD LOADING", 36, 17, text_c)
    layers = [("panel", base), ("text", words)]
    segs, sx, sy = 10, PW - 120, 15
    for i in range(segs):
        seg = Canvas(PW + 2, H + 2)
        seg.rect(sx + i * 10, sy, 8, 10, "#fbbf24" if i < 6 else "#f59e0b")
        layers.append((f"seg{i + 1}@load{i + 1}", seg))
    track = Canvas(PW + 2, H + 2)
    for i in range(segs):
        for yy in range(sy, sy + 10):
            for xx in range(sx + i * 10, sx + i * 10 + 8):
                if yy in (sy, sy + 9) or xx in (sx + i * 10, sx + i * 10 + 7):
                    track.set(xx, yy, text_c)
    layers.insert(2, ("track", track))
    return PW + 2, H + 2, layers


SCENES = {
    "banner-light": lambda: banner("light"),
    "banner-dark": lambda: banner("dark"),
    "vickie-light": lambda: project_panel("light", "vickie"),
    "vickie-dark": lambda: project_panel("dark", "vickie"),
    "hazne-light": lambda: project_panel("light", "hazne"),
    "hazne-dark": lambda: project_panel("dark", "hazne"),
    "next-light": lambda: next_panel("light"),
    "next-dark": lambda: next_panel("dark"),
}

# ---------------------------------------------------------------- output

PACK_LUA = """
local dir = app.params["dir"]
local out = app.params["out"]
local w, h = tonumber(app.params["w"]), tonumber(app.params["h"])
local spr = Sprite(w, h, ColorMode.RGB)
local first = spr.layers[1]
local names = {}
for line in io.lines(dir .. "/order.txt") do table.insert(names, line) end
for i, name in ipairs(names) do
  local layer = (i == 1) and first or spr:newLayer()
  layer.name = name
  local img = Image{ fromFile = dir .. "/" .. i .. ".png" }
  spr:newCel(layer, 1, img, Point(0, 0))
  if string.find(name, "@blink") or string.find(name, "@flicker") then layer.isVisible = false end
end
spr:saveAs(out)
"""


def write_aseprite(name, w, h, layers):
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "order.txt"), "w") as f:
            for i, (lname, cv) in enumerate(layers, 1):
                cv.to_image().save(os.path.join(tmp, f"{i}.png"))
                f.write(lname + "\n")
        lua = os.path.join(tmp, "pack.lua")
        with open(lua, "w") as f:
            f.write(PACK_LUA)
        out = os.path.join(ART, name + ".aseprite")
        subprocess.run(
            [ASEPRITE, "-b", "--script-param", f"dir={tmp}", "--script-param", f"out={out}",
             "--script-param", f"w={w}", "--script-param", f"h={h}", "--script", lua],
            check=True, capture_output=True,
        )
    return out


def main():
    if "--force" not in sys.argv:
        sys.exit("draw.py overwrites art/*.aseprite; run with --force if that is what you want.")
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    for name, make in SCENES.items():
        if only and name not in only:
            continue
        w, h, layers = make()
        print("drew", os.path.relpath(write_aseprite(name, w, h, layers), ROOT))


if __name__ == "__main__":
    main()
