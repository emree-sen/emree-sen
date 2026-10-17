# art

One layered Aseprite file per image, in a light and a dark version. `python3 tools/build.py` turns every `*.aseprite` here into `assets/*.svg` (2× scale, crisp edges).

- Layers are read bottom to top; plain layers are flattened together.
- A layer named `name@anim` is animated: `@blink` (shown briefly, hidden by default), `@cursor`, `@flicker`, `@twinkle1`–`@twinkle3`, `@drift` (scrolls left and wraps), `@load1`–`@load10`.
- `vickie-icon.png` is Vickie's app icon pixelled to 48×48 (PixelLab image-to-pixelart, then brand colours, an outline and the eyes by hand); the Vickie panel shows it.
- The banner (a desk by a window, 268×84, built at 3×) is drawn by `tools/room.py`. Its bookshelf, lamp and plant come from `pixellab-day.png`, a PixelLab (pixflux) redraw of the day scene; the night banner relights those same pixels.
- `tools/draw.py --force` redraws everything from code and overwrites these files.

Aseprite is found at the Steam path on macOS; set `ASEPRITE=/path/to/aseprite` if it lives elsewhere.
