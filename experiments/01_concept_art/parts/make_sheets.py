#!/usr/bin/env python3
"""Labelled comparison rows for the part-extraction experiments: sheets/<key>.jpg (missing files are skipped)."""
import glob, os, sys
from PIL import Image, ImageDraw, ImageFont
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 28); H = 720
REF = {"chair": "d1", "cushion": "d1", "drone": "p3", "rotor": "p3", "bike": "d2", "wheel": "d2", "buckle": "d3"}
def row(key, items):
    tiles = []
    for label, pat in items:
        fs = sorted(glob.glob(pat))
        if not fs: continue
        im = Image.open(fs[0]).convert("RGB"); im = im.resize((round(im.width * H / im.height), H))
        t = Image.new("RGB", (im.width, H + 44), "white"); t.paste(im, (0, 44)); ImageDraw.Draw(t).text((8, 6), label, fill="black", font=font); tiles.append(t)
    s = Image.new("RGB", (sum(t.width for t in tiles), H + 44), "white"); x = 0
    for t in tiles: s.paste(t, (x, 0)); x += t.width
    s.save(f"sheets/{key}.jpg", quality=88); print(key, s.size, len(tiles))
for o in ["chair", "drone"]:
    row(f"e1_{o}", [("codex", f"codex/e1_{o}.png"), ("agy", f"agy/e1_{o}.*g"), ("qwen21 s1", f"qwen21/e1_{o}_s1.png"), ("qwen21 s2", f"qwen21/e1_{o}_s2.png"), ("qwen2512", f"qwen2512/e1_{o}_s1.png")])
for e, objs in [("e2", ["chair", "drone", "bike"]), ("e3", ["rotor", "wheel", "cushion", "buckle"])]:
    for o in objs:
        row(f"{e}_{o}", [("reference", f"../codex/{REF[o]}_run1.png"), ("codex", f"codex/{e}_{o}.png"), ("agy", f"agy/{e}_{o}.*g"), ("qwen21 s1", f"qwen21/{e}_{o}_s1.png"), ("qwen21 s2", f"qwen21/{e}_{o}_s2.png"), ("edit2511 s1", f"qwen_edit2511/{e}_{o}_s1.png"), ("edit2511 s2", f"qwen_edit2511/{e}_{o}_s2.png")])
