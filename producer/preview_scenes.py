"""Contact sheet of a script's animated scenes, for the animator to look at its own work.
Usage: python producer/preview_scenes.py scripts/queue/<id>.json out.png [--short] [--only-custom] [--t 0.4,1.5,3]"""
import argparse
import json
import sys
from pathlib import Path

import cairocffi as cairo
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).parent))
from anim import Painter  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("script")
ap.add_argument("out")
ap.add_argument("--short", action="store_true")
ap.add_argument("--only-custom", action="store_true")
ap.add_argument("--t", default="2.5")
args = ap.parse_args()
s = json.loads(Path(args.script).read_text())
scenes = s["short"]["scenes"] if args.short else s["scenes"]
W, H = (1080, 1920) if args.short else (1920, 1080)
times = [float(x) for x in args.t.split(",")]
tiles = []
for i, sc in enumerate(scenes):
    a = sc.get("anim")
    if not a or (args.only_custom and a.get("layout") != "custom"):
        continue
    for t in times:
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
        ctx = cairo.Context(surf)
        Painter(W, H, i).frame(ctx, a, t, max(4.0, t + 0.5))
        surf.write_to_png("/tmp/_pv.png")
        im = Image.open("/tmp/_pv.png").convert("RGB").resize((W // 4, H // 4))
        ImageDraw.Draw(im).text((8, 6), f"{i + 1} {a.get('layout')} {a.get('fn', a.get('icon', ''))} t={t}", fill=(255, 80, 80))
        tiles.append(im)
cols = 4 if not args.short else 6
rows = (len(tiles) + cols - 1) // cols
sheet = Image.new("RGB", (cols * (W // 4), max(1, rows) * (H // 4)))
for k, im in enumerate(tiles):
    sheet.paste(im, ((k % cols) * (W // 4), (k // cols) * (H // 4)))
sheet.save(args.out)
print(f"{len(tiles)} tiles -> {args.out}")
