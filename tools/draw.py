"""Draws the first version of every scene into art/<scene>.aseprite.

This is a one-off generator: after it has run, the .aseprite files are the
source and are edited by hand. Running it again overwrites them, so it asks
for --force.

Each scene is a list of layers, bottom to top. A layer whose name has an
'@' is animated by build.py ("clouds@drift", "led1@seq4-100-10s").
"""

import math
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
import room  # noqa: E402
from pixel import Canvas, outline, text, text_mask  # noqa: E402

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

def load_vickie_icon():
    """Vickie's app icon, pixelled to 48x48 (PixelLab image-to-pixelart, cleaned by hand)."""
    from PIL import Image

    return Canvas.from_image(Image.open(os.path.join(ART, "vickie-icon.png")))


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
        tile_bg, tile_edge = "#7047f5", INK
    else:
        tile_bg, tile_edge = CREAM, "#c9b9a0" if theme == "light" else "#6b5a4d"
    for y in range(ty0, ty0 + ts):
        for x in range(tx0, tx0 + ts):
            edge = x in (tx0, tx0 + ts - 1) or y in (ty0, ty0 + ts - 1)
            if edge and (x in (tx0, tx0 + ts - 1)) and (y in (ty0, ty0 + ts - 1)):
                continue
            art.set(x, y, tile_edge if edge else tile_bg)
    if name == "vickie":
        art.blit(load_vickie_icon(), tx0 + 1, ty0 + 1)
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
    "banner-light": lambda: room.scene("light"),
    "banner-dark": lambda: room.scene("dark"),
    "vickie-light": lambda: project_panel("light", "vickie"),
    "vickie-dark": lambda: project_panel("dark", "vickie"),
    "hazne-light": lambda: project_panel("light", "hazne"),
    "hazne-dark": lambda: project_panel("dark", "hazne"),
    "next-light": lambda: next_panel("light"),
    "next-dark": lambda: next_panel("dark"),
    "newyear-light": lambda: room.scene("light", newyear=True),
    "newyear-dark": lambda: room.scene("dark", newyear=True),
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
  if string.find(name, "@blink") or string.find(name, "@flicker") or string.find(name, "sh$") then layer.isVisible = false end
end
spr:saveAs(out)
"""


def write_aseprite(name, w, h, layers, art_dir=ART):
    with tempfile.TemporaryDirectory() as tmp:
        with open(os.path.join(tmp, "order.txt"), "w") as f:
            for i, (lname, cv) in enumerate(layers, 1):
                cv.to_image().save(os.path.join(tmp, f"{i}.png"))
                f.write(lname + "\n")
        lua = os.path.join(tmp, "pack.lua")
        with open(lua, "w") as f:
            f.write(PACK_LUA)
        out = os.path.join(art_dir, name + ".aseprite")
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
