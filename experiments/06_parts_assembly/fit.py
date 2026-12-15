# ../03_retopo/.venv/bin/python -I fit.py   -> out/fit.json  (similarity transforms, Blender Z-up coords)
# Task 4: register each separately generated part to its region of the whole-drone TRELLIS.2 mesh (layout guide).
import json, itertools, os, numpy as np, trimesh
from scipy.spatial import cKDTree
H = os.path.dirname(os.path.abspath(__file__)); I = os.path.join(H, "../02_image_to_3d/out")
rng = np.random.default_rng(0)
C = np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float)  # glTF Y-up -> Blender Z-up


def pts(p, n):
    m = trimesh.load(p, force="mesh", process=False); s, _ = trimesh.sample.sample_surface(m, n, seed=0); return np.asarray(s) @ C.T


W = pts(os.path.join(I, "trellis2_codex_p3.glb"), 120000)
mn, mx = W.min(0), W.max(0); c = (mn + mx) / 2; hx = (mx[0] - mn[0]) / 2; hz = mx[2] - mn[2]
ax = np.abs(W[:, 0] - c[0])
side = W[ax > 0.42 * hx]
regions = {}
for sx, sn in ((-1, "L"), (1, "R")):
    S = side[np.sign(side[:, 0] - c[0]) == sx]; ymed = np.median(S[:, 1])   # split each side into front / rear rotor by depth
    regions["rotor_F" + sn] = S[S[:, 1] < ymed]; regions["rotor_B" + sn] = S[S[:, 1] >= ymed]
core = W[ax <= 0.42 * hx]
low = core[:, 2] < mn[2] + 0.3 * hz
regions["clamp"] = core[low & (np.abs(core[:, 0] - c[0]) < 0.25 * hx)]; regions["body"] = core[~low]
PARTS = {"rotor": "trellis2_codexpart_e3_rotor.glb", "body": "trellis2_codexpart_e3_body.glb", "clamp": "trellis2_codexpart_e3_clamp.glb"}
ROT = []
for perm in itertools.permutations(range(3)):
    for sg in itertools.product((1, -1), repeat=3):
        R = np.zeros((3, 3))
        for i in range(3): R[i, perm[i]] = sg[i]
        if np.linalg.det(R) > 0: ROT.append(R)
a = np.pi / 4; Y45 = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
ROT = ROT + [Y45 @ R for R in ROT]


def umeyama(A, B):
    ma, mb = A.mean(0), B.mean(0); A0, B0 = A - ma, B - mb
    U, S, Vt = np.linalg.svd(B0.T @ A0 / len(A)); d = np.sign(np.linalg.det(U @ Vt)); D = np.diag([1, 1, d])
    R = U @ D @ Vt; s = (S * np.diag(D)).sum() / (A0 ** 2).sum(1).mean(); return s, R, mb - s * R @ ma


def fit(P, T, reflect_ok):
    tree = cKDTree(T); Ps = P[rng.choice(len(P), 4000, replace=False)]; Ts = T[rng.choice(len(T), min(4000, len(T)), replace=False)]
    diag = np.linalg.norm(T.max(0) - T.min(0)); best = None
    for refl in ((False, True) if reflect_ok else (False,)):
        Q = Ps * np.array([-1, 1, 1]) if refl else Ps
        for R0 in ROT:
            q = Q @ R0.T; s0 = np.linalg.norm(T.max(0) - T.min(0)) / np.linalg.norm(q.max(0) - q.min(0))
            s, R, t = s0, R0, (T.max(0) + T.min(0)) / 2 - s0 * (q.max(0) + q.min(0)) / 2
            for _ in range(40):
                X = s * Q @ R.T + t; d, i = tree.query(X); k = d <= np.quantile(d, 0.8)
                s, R, t = umeyama(Q[k], T[i[k]]); s = float(np.clip(s, 0.75 * s0, 1.3 * s0)); t = T[i[k]].mean(0) - s * R @ Q[k].mean(0)
            X = s * Q @ R.T + t; d1 = tree.query(X)[0]; d2 = cKDTree(X).query(Ts)[0]
            sc = (np.sort(d1)[:int(.9 * len(d1))].mean() + np.sort(d2)[:int(.9 * len(d2))].mean()) / 2 / diag
            if best is None or sc < best[0]: best = (sc, s, R, t, refl)
    sc, s, R, t, refl = best; M = np.eye(4); M[:3, :3] = s * R @ (np.diag([-1, 1, 1]) if refl else np.eye(3)); M[:3, 3] = t
    return dict(residual_pct=round(sc * 100, 3), scale=round(s, 4), reflected=bool(refl), matrix=M.tolist())


out = {}
cache = {k: pts(os.path.join(I, f), 40000) for k, f in PARTS.items() if os.path.exists(os.path.join(I, f))}
for rn, T in regions.items():
    k = "rotor" if rn.startswith("rotor") else rn
    if k not in cache: continue
    out[rn] = dict(part=PARTS[k], region_points=len(T), **fit(cache[k], T, k == "rotor")); print(rn, {a_: b for a_, b in out[rn].items() if a_ != "matrix"}, flush=True)
json.dump(out, open(os.path.join(H, "out/fit.json"), "w"), indent=1)
