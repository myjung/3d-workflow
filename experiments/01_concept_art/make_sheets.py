#!/usr/bin/env python3
"""Builds labelled side-by-side comparison sheets: sheets/<prompt_run>.jpg"""
import glob, os
from PIL import Image, ImageDraw, ImageFont
ORDER = ["codex", "agy", "local_flux3_klein", "local_qwen21", "local_h3_image", "local_qwen2512", "local_zimage_turbo"]
H = 1024
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 34)
os.makedirs("sheets", exist_ok=True)
for key in ["p1_run1", "p1_run2", "p2_run1", "p3_run1", "p4_run1"]:
    tiles = []
    for m in ORDER:
        fs = glob.glob(f"{m}/{key}.png") + glob.glob(f"{m}/{key}.jpg")
        if not fs: continue
        im = Image.open(fs[0]).convert("RGB"); src = im.size
        im = im.resize((round(im.width * H / im.height), H), Image.LANCZOS)
        t = Image.new("RGB", (im.width, H + 56), "white"); t.paste(im, (0, 56))
        ImageDraw.Draw(t).text((10, 8), f"{m}  {src[0]}x{src[1]}", fill="black", font=font)
        tiles.append(t)
    if not tiles: continue
    cols = 2 if key[:2] in ("p2", "p4") else (3 if len(tiles) > 4 else len(tiles))
    rows = [tiles[i:i + cols] for i in range(0, len(tiles), cols)]
    W = max(sum(t.width for t in r) for r in rows)
    sheet = Image.new("RGB", (W, len(rows) * (H + 56)), "white")
    for ri, r in enumerate(rows):
        x = 0
        for t in r: sheet.paste(t, (x, ri * (H + 56))); x += t.width
    sheet.save(f"sheets/{key}.jpg", quality=90); print(key, sheet.size)
