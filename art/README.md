# art

One layered Aseprite file per image, in a light and a dark version. `python3 tools/build.py` turns every `*.aseprite` here into `assets/*.svg` (2× scale, crisp edges).

- Layers are read bottom to top; plain layers are flattened together.
- A layer named `name@anim` is animated: `@blink` (shown briefly, hidden by default), `@cursor`, `@flicker`, `@twinkle1`–`@twinkle3`, `@drift` (scrolls left and wraps), `@load1`–`@load10`.
- `vickie64.png` is Vickie's 64 px sprite; the banner and the Vickie panel use it.
- `tools/draw.py --force` redraws everything from code and overwrites these files.

Aseprite is found at the Steam path on macOS; set `ASEPRITE=/path/to/aseprite` if it lives elsewhere.
