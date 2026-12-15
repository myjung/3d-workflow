#!/usr/bin/env python3
"""Split a 4-view turnaround sheet (front,left,back,right in one row) into 4 images by detecting background gaps.
usage: split_views.py <sheet> <out_prefix>  -> <out_prefix>_{front,left,back,right}.png"""
import sys
import numpy as np
from PIL import Image
im = Image.open(sys.argv[1]).convert("RGB"); a = np.asarray(im).astype(int)
bg = np.median(np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3)]), axis=0)
fg = (np.abs(a - bg).sum(axis=2) > 40)
col = fg.sum(axis=0) > max(3, a.shape[0] * 0.004)
runs = []; start = None
for x, v in enumerate(col):
    if v and start is None: start = x
    if not v and start is not None: runs.append([start, x]); start = None
if start is not None: runs.append([start, len(col)])
merged = []
for r in runs:  # merge runs separated by tiny gaps
    if merged and r[0] - merged[-1][1] < a.shape[1] * 0.012: merged[-1][1] = r[1]
    else: merged.append(r)
merged = [r for r in merged if r[1] - r[0] > a.shape[1] * 0.03]
if len(merged) != 4:
    print(f"WARNING: found {len(merged)} figures, falling back to equal quarters"); q = a.shape[1] // 4; cuts = [(i * q, (i + 1) * q) for i in range(4)]
else:
    mids = [0] + [(merged[i][1] + merged[i + 1][0]) // 2 for i in range(3)] + [a.shape[1]]; cuts = list(zip(mids[:-1], mids[1:]))
for name, (x0, x1) in zip(("front", "left", "back", "right"), cuts):
    im.crop((x0, 0, x1, im.height)).save(f"{sys.argv[2]}_{name}.png"); print(name, x0, x1)
