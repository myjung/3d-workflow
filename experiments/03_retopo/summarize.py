# .venv/bin/python summarize.py  -> out/summary.json, out/summary.md, renders/<asset>_sheet.png
# Score (0-100), documented in README: shape 40 + regularity 25 + quad ratio 15 + clean topology 10 + quad angle 10.
import json, glob, os
from PIL import Image, ImageDraw, ImageFont
HERE = os.path.dirname(os.path.abspath(__file__))
ORDER = ["prep", "decimate", "quadriflow", "instantmeshes", "quadwild", "quadwild_org"]


def score(m):
    if m.get("failed"): return 0.0
    shape = max(0.0, 1 - m["chamfer_pct"] / 0.25)              # 0.25% of bbox diagonal -> 0
    reg = max(0.0, 1 - m["irregular_ratio"] / 0.25)            # 25% irregular interior verts -> 0
    quad = m["quad_ratio"]
    clean = (0.5 if m["nonmanifold_edges"] == 0 else 0) + (0.5 if m["boundary_edges"] == 0 else max(0.0, 0.5 - m["boundary_edges"] / 200))
    ang = max(0.0, 1 - (m["quad_angle_dev_mean"] or 45) / 20) if m["quads"] else 0.0
    return round(40 * shape + 25 * reg + 15 * quad + 10 * clean + 10 * ang, 1)


rows = []; allm = {}
for p in sorted(glob.glob(os.path.join(HERE, "out/*/metrics.json"))):
    r = json.load(open(p)); a = r["asset"]; allm[a] = r
    for k in ORDER:
        m = r["methods"].get(k)
        if m is None: continue
        m["score"] = score(m); rows.append((a, k, m))
json.dump(allm, open(os.path.join(HERE, "out/summary.json"), "w"), indent=1)

L = ["| asset | method | faces | quad% | irregular% | extreme poles | nonmanifold | boundary | comps | chamfer% | p95 acc% | angle dev | time s | score |", "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
for a, k, m in rows:
    if m.get("failed"): L.append(f"| {a} | {k} | FAILED | | | | | | | | | | {m.get('time_s', '')} | 0 |"); continue
    L.append(f"| {a} | {k} | {m['faces']} | {m['quad_ratio'] * 100:.0f} | {m['irregular_ratio'] * 100:.1f} | {m['extreme_poles']} | {m['nonmanifold_edges']} | {m['boundary_edges']} | {m['components']} | {m['chamfer_pct']:.3f} | {m['acc_p95_pct']:.3f} | {m['quad_angle_dev_mean'] or '-'} | {m['time_s']} | {m['score']} |")
L += ["", "| method | assets ok | mean score | mean chamfer% | mean irregular% | mean time s |", "|---|---|---|---|---|---|"]
for k in ORDER:
    ms = [m for a, kk, m in rows if kk == k]; ok = [m for m in ms if not m.get("failed")]
    if not ms: continue
    avg = lambda f: sum(f(m) for m in ok) / max(len(ok), 1)
    L.append(f"| {k} | {len(ok)}/{len(ms)} | {sum(m['score'] for m in ms) / len(ms):.1f} | {avg(lambda m: m['chamfer_pct']):.3f} | {avg(lambda m: m['irregular_ratio']) * 100:.1f} | {avg(lambda m: m['time_s']):.1f} |")
open(os.path.join(HERE, "out/summary.md"), "w").write("\n".join(L) + "\n"); print("\n".join(L[-len(ORDER) - 3:]))

try: font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
except Exception: font = ImageFont.load_default()
T = 480
for a, r in allm.items():
    cols = ["orig"] + [k for k in ORDER if k in r["methods"] and not r["methods"][k].get("failed")]
    sheet = Image.new("RGB", (T * len(cols), T * 2 + 60), "white"); d = ImageDraw.Draw(sheet)
    for i, k in enumerate(cols):
        for j, tag in enumerate(("full", "zoom")):
            p = os.path.join(HERE, "renders", a, f"{k}_{tag}.png")
            if os.path.exists(p): sheet.paste(Image.open(p).convert("RGB").resize((T, T)), (i * T, 60 + j * T))
        m = r["methods"].get(k)
        lab = f"{k}  {m['faces']}f  cd {m['chamfer_pct']:.3f}%  s{m['score']}" if m else f"orig  {r['orig']['faces']}f"
        d.text((i * T + 8, 16), lab, fill="black", font=font)
    sheet.save(os.path.join(HERE, "renders", f"{a}_sheet.png"))
