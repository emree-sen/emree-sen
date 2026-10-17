"""Builds assets/*.svg from art/*.aseprite.

    python3 tools/build.py            # every scene
    python3 tools/build.py --png DIR  # also write 2x PNG stills to DIR

Layers are read bottom to top. Consecutive plain layers are flattened into
one; a layer whose name has '@anim' becomes its own animated group (see ANIM
below). Hidden layers are included: the closed-eye overlay is hidden in the
.aseprite only so the editor shows Vickie with her eyes open.
"""

import glob
import os
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(__file__))
from pixel import Canvas, svg_paths  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "art")
OUT = os.path.join(ROOT, "assets")
SCALE = 2
ASEPRITE = os.environ.get(
    "ASEPRITE",
    os.path.expanduser(
        "~/Library/Application Support/Steam/steamapps/common/Aseprite/"
        "Aseprite.app/Contents/MacOS/aseprite"
    ),
)

# name -> (default style, keyframes); "steps(1,end)" keeps every change a hard cut.
ANIM = {
    "blink": ("opacity:0;animation:blink 6s steps(1,end) infinite",
              "@keyframes blink{0%{opacity:0}86%{opacity:1}89%{opacity:0}92%{opacity:1}95%{opacity:0}}"),
    "cursor": ("animation:cursor 1.1s steps(1,end) infinite",
               "@keyframes cursor{0%{opacity:1}50%{opacity:0}}"),
    "flicker": ("opacity:0;animation:flicker 3.7s steps(1,end) infinite",
                "@keyframes flicker{0%{opacity:0}20%{opacity:.7}24%{opacity:0}61%{opacity:.5}64%{opacity:0}}"),
    "twinkle1": ("animation:twinkle 2.6s steps(1,end) infinite",
                 "@keyframes twinkle{0%{opacity:1}50%{opacity:.15}}"),
    "twinkle2": ("animation:twinkle 3.4s steps(1,end) -1.2s infinite", ""),
    "twinkle3": ("animation:twinkle 4.3s steps(1,end) -2.1s infinite", ""),
}
LOAD_STEPS = 10


def anim_css(name, width):
    if name == "drift":
        return (f"animation:drift 150s steps({width}) infinite",
                f"@keyframes drift{{to{{transform:translateX(-{width}px)}}}}")
    m = re.fullmatch(r"load(\d+)", name)
    if m:
        i = int(m.group(1))
        at = round(i * 80 / (LOAD_STEPS + 1))
        return (f"animation:{name} 4s steps(1,end) infinite",
                f"@keyframes {name}{{0%{{opacity:0}}{at}%{{opacity:1}}92%{{opacity:0}}}}")
    return ANIM[name]


EXPORT_LUA = """
local spr = app.open(app.params["file"])
local dir = app.params["dir"]
local f = io.open(dir .. "/order.txt", "w")
local n = 0
local function walk(layers)
  for _, layer in ipairs(layers) do
    if layer.isGroup then
      walk(layer.layers)
    else
      n = n + 1
      local img = Image(spr.width, spr.height, ColorMode.RGB)
      local cel = layer:cel(1)
      if cel then img:drawImage(cel.image, cel.position) end
      img:saveAs(dir .. "/" .. n .. ".png")
      f:write(layer.name .. "\\n")
    end
  end
end
walk(spr.layers)
f:close()
"""


def read_aseprite(path):
    from PIL import Image

    with tempfile.TemporaryDirectory() as tmp:
        lua = os.path.join(tmp, "export.lua")
        with open(lua, "w") as f:
            f.write(EXPORT_LUA)
        subprocess.run(
            [ASEPRITE, "-b", "--script-param", f"file={path}", "--script-param", f"dir={tmp}",
             "--script", lua],
            check=True, capture_output=True,
        )
        names = open(os.path.join(tmp, "order.txt")).read().splitlines()
        layers = []
        for i, name in enumerate(names, 1):
            layers.append((name, Canvas.from_image(Image.open(os.path.join(tmp, f"{i}.png")))))
    return layers


def to_svg(layers, label):
    w, h = layers[0][1].w, layers[0][1].h
    css, keyframes, body = [], [], []
    flat = None

    def flush():
        nonlocal flat
        if flat is not None:
            body.append(svg_paths(flat))
            flat = None

    for i, (name, cv) in enumerate(layers):
        if cv.is_empty():
            continue
        anim = name.split("@", 1)[1] if "@" in name else None
        if not anim:
            if flat is None:
                flat = Canvas(w, h)
            flat.blit(cv, 0, 0)
            continue
        flush()
        style, frames = anim_css(anim, w)
        cls = f"a{i}"
        css.append(f".{cls}{{{style}}}")
        if frames and frames not in keyframes:
            keyframes.append(frames)
        if anim == "drift":
            body.append(f'<g class="{cls}"><g id="d{i}">{svg_paths(cv)}</g>'
                        f'<use href="#d{i}" xlink:href="#d{i}" x="{w}"/></g>')
        else:
            body.append(f'<g class="{cls}">{svg_paths(cv)}</g>')
    flush()
    style = "".join(css + keyframes) + "@media (prefers-reduced-motion:reduce){*{animation:none!important}}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        f'width="{w * SCALE}" height="{h * SCALE}" viewBox="0 0 {w} {h}" '
        f'shape-rendering="crispEdges" role="img" aria-label="{label}">'
        f"<title>{label}</title><style>{style}</style>{''.join(body)}</svg>\n"
    )


LABELS = {
    "banner": "Emre Şen: I build tools for learning. A pixel landscape with Vickie the mouse and the Hazne arch.",
    "vickie": "Vickie: learn coding and AI by playing. Live on iOS and Android, in English and Turkish.",
    "hazne": "Hazne: a vault for reading and learning. Free for macOS, Windows and Linux, in English and Turkish.",
    "next": "Next world loading.",
}


def still(layers):
    """The first frame, as a viewer with animations would see it at t=0."""
    w, h = layers[0][1].w, layers[0][1].h
    cv = Canvas(w, h)
    for name, layer in layers:
        anim = name.split("@", 1)[1] if "@" in name else None
        if anim in ("blink", "flicker"):
            continue
        cv.blit(layer, 0, 0)
    return cv


def main():
    png_dir = None
    if "--png" in sys.argv:
        png_dir = sys.argv[sys.argv.index("--png") + 1]
        os.makedirs(png_dir, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    for path in sorted(glob.glob(os.path.join(ART, "*.aseprite"))):
        name = os.path.splitext(os.path.basename(path))[0]
        layers = read_aseprite(path)
        label = LABELS.get(name.rsplit("-", 1)[0], name)
        svg = to_svg(layers, label)
        out = os.path.join(OUT, name + ".svg")
        with open(out, "w") as f:
            f.write(svg)
        print(f"built assets/{name}.svg  {len(svg) / 1024:.0f} KB")
        if png_dir:
            im = still(layers).to_image()
            im.resize((im.width * SCALE, im.height * SCALE), 0).save(os.path.join(png_dir, name + ".png"))


if __name__ == "__main__":
    main()
