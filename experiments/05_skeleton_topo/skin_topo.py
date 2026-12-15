# nice -n 19 blender -b -t 4 -P skin_topo.py -- <orig.glb> <skeleton.fbx> <name> [target_faces]
# Task 3: skeleton-driven topology. UniRig skeleton -> edge graph -> Skin modifier tubes (radius from local thickness)
# -> Subdivision -> Shrinkwrap onto the TRELLIS.2 surface. Metrics match 03_retopo/run_asset.py.
import bpy, bmesh, sys, os, json, time, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
a = sys.argv[sys.argv.index("--") + 1:]
INP, SKEL, NAME = a[0], a[1], a[2]; TARGET = int(a[3]) if len(a) > 3 else 10000
OUT = os.path.join(HERE, "out", NAME); os.makedirs(OUT, exist_ok=True)
NS = 40000; rng = np.random.default_rng(0)


def log(*x): print("[skintopo]", *x, flush=True)


def only(o):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o


def tri_arrays(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); mw = o.matrix_world
    v = np.array([(mw @ x.co)[:] for x in bm.verts], dtype=np.float64).reshape(-1, 3)
    f = np.array([[x.index for x in fa.verts] for fa in bm.faces], dtype=np.int64).reshape(-1, 3)
    bm.free(); return v, f


def sample(v, f, n):
    p, q, r = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(q - p, r - p), axis=1)
    idx = rng.choice(len(f), n, p=area / area.sum())
    r1 = np.sqrt(rng.random(n))[:, None]; r2 = rng.random(n)[:, None]
    return (1 - r1) * p[idx] + r1 * (1 - r2) * q[idx] + r1 * r2 * r[idx]


def bvh_of(v, f): return BVHTree.FromPolygons([tuple(x) for x in v], [tuple(int(i) for i in x) for x in f])


def dists(pts, bvh): return np.array([bvh.find_nearest(Vector(p))[3] or 0.0 for p in pts])


def topo(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    nf = len(bm.faces); tri = sum(1 for f in bm.faces if len(f.verts) == 3); quad = sum(1 for f in bm.faces if len(f.verts) == 4)
    interior = [v for v in bm.verts if v.link_edges and not v.is_boundary]; reg = 4 if quad >= tri else 6
    irr = sum(1 for v in interior if len(v.link_edges) != reg)
    hi = sum(1 for v in interior if len(v.link_edges) >= reg + 2 or len(v.link_edges) <= max(2, reg - 2))
    dev = [abs(math.degrees(l.calc_angle()) - 90) for f in bm.faces if len(f.verts) == 4 for l in f.loops]
    seen = set(); comps = 0
    for v in bm.verts:
        if v.index in seen: continue
        comps += 1; st = [v]; seen.add(v.index)
        while st:
            x = st.pop()
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen: seen.add(y.index); st.append(y)
    r = dict(verts=len(bm.verts), faces=nf, tris=tri, quads=quad, ngons=nf - tri - quad, quad_ratio=round(quad / max(nf, 1), 4),
             nonmanifold_edges=sum(1 for e in bm.edges if len(e.link_faces) > 2 or len(e.link_faces) == 0), boundary_edges=sum(1 for e in bm.edges if len(e.link_faces) == 1),
             components=comps, irregular_verts=irr, irregular_ratio=round(irr / max(len(interior), 1), 4), extreme_poles=hi,
             quad_angle_dev_mean=round(float(np.mean(dev)), 2) if dev else None)
    bm.free(); return r


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=INP)
ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
orig = bpy.context.view_layer.objects.active; orig.name = "orig"
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
only(orig); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=1e-5); bpy.ops.object.mode_set(mode="OBJECT")
ov, of = tri_arrays(orig); mn, mx = ov.min(0), ov.max(0); DIAG = float(np.linalg.norm(mx - mn)); SIZE = float((mx - mn).max())
obvh = bvh_of(ov, of); opts = sample(ov, of, NS)

before = set(bpy.data.objects)
try: bpy.ops.import_scene.fbx(filepath=SKEL)
except Exception: bpy.ops.wm.fbx_import(filepath=SKEL)
new = [o for o in bpy.data.objects if o not in before]
arm = next(o for o in new if o.type == "ARMATURE")
joints = {}; edges = []; tips = []
for b in arm.data.bones:
    joints[b.name] = arm.matrix_world @ b.head_local
for b in arm.data.bones:
    if b.parent: edges.append((b.parent.name, b.name))
    if not b.children: joints[b.name + "_tip"] = arm.matrix_world @ b.tail_local; edges.append((b.name, b.name + "_tip")); tips.append(b.name)
# UniRig writes its own normalized copy of the mesh next to the armature: fit rotation(24) + uniform scale + translation back to the original
fm = [o for o in new if o.type == "MESH"]
if fm:
    import itertools
    fv = np.concatenate([np.array([(o.matrix_world @ v.co)[:] for v in o.data.vertices]) for o in fm]); sub = fv[rng.choice(len(fv), min(3000, len(fv)), replace=False)]
    best = None
    for perm in itertools.permutations(range(3)):
        for sg in itertools.product((1, -1), repeat=3):
            R = np.zeros((3, 3))
            for i in range(3): R[i, perm[i]] = sg[i]
            if np.linalg.det(R) < 0: continue
            q = fv @ R.T; sc_ = (mx - mn).sum() / (q.max(0) - q.min(0)).sum(); tr = (mn + mx) / 2 - sc_ * (q.max(0) + q.min(0)) / 2
            err = dists(sub @ R.T * sc_ + tr, obvh).mean()
            if best is None or err < best[0]: best = (err, R, sc_, tr)
    err, R, sc_, tr = best; log("align err %.5f scale %.4f R %s" % (err, sc_, R.tolist()))
    for k in joints: joints[k] = Vector((np.array(joints[k][:]) @ R.T * sc_ + tr).tolist())


def inside(p):
    n = 0; o = Vector(p); d = Vector((0.577, 0.577, 0.577))
    for _ in range(200):
        h = obvh.ray_cast(o, d)
        if h[0] is None: break
        n += 1; o = h[0] + d * 1e-5
    return n % 2 == 1


for b in tips:  # FBX leaf tails have arbitrary length: cut them where they leave the body
    p0, p1 = joints[b], joints[b + "_tip"]; last = p0
    for i in range(1, 41):
        q = p0.lerp(p1, i / 40)
        if not inside(q): break
        last = q
    joints[b + "_tip"] = last
J = np.array([joints[k][:] for k in joints]); names = list(joints)
log("bones", len(arm.data.bones), "joints", len(J), "skeleton bbox", J.min(0).round(3), J.max(0).round(3), "mesh bbox", mn.round(3), mx.round(3))
res = {"asset": NAME, "bones": len(arm.data.bones), "skeleton_bbox": [J.min(0).tolist(), J.max(0).tolist()], "mesh_bbox": [mn.tolist(), mx.tolist()], "variants": {}}

# ---------- edge graph with subdivided bones and local-thickness radii ----------
t0 = time.time()
STEP = SIZE * 0.04
verts = []; es = []; vid = {}
for k in names: vid[k] = len(verts); verts.append(Vector(joints[k]))
for pa, ch in edges:
    p0, p1 = joints[pa], joints[ch]; n = max(1, int((p1 - p0).length / STEP)); prev = vid[pa]
    for i in range(1, n):
        verts.append(p0.lerp(p1, i / n)); es.append((prev, len(verts) - 1)); prev = len(verts) - 1
    es.append((prev, vid[ch]))


adj = {}
for i, j in es: adj.setdefault(i, []).append(j); adj.setdefault(j, []).append(i)
MODE = os.environ.get("SKIN_RADIUS", "rays")


def radius(i):
    p = verts[i]; near = obvh.find_nearest(p)[3] or SIZE * 0.01
    if MODE == "nearest": return max(SIZE * 0.004, near)
    nb = adj.get(i, [])
    if len(nb) <= 2 and nb:
        ax = sum(((verts[j] - p).normalized() * (1 if k == 0 else -1) for k, j in enumerate(nb)), Vector()).normalized() if len(nb) == 2 else (verts[nb[0]] - p).normalized()
        u = ax.orthogonal().normalized(); w_ = ax.cross(u)
        dirs = [u * math.cos(t) + w_ * math.sin(t) for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)]
    else:
        g = rng.normal(size=(48, 3)); dirs = [Vector(x / np.linalg.norm(x)) for x in g]
    hs = [h[3] for h in (obvh.ray_cast(p, d) for d in dirs) if h[3] is not None]
    r = float(np.median(hs)) if hs else near
    return float(np.clip(r, max(SIZE * 0.004, near), max(near * 4, SIZE * 0.02)))


rad = [radius(i) for i in range(len(verts))]
me = bpy.data.meshes.new("skel"); me.from_pydata([v[:] for v in verts], es, []); me.update()
sk = bpy.data.objects.new("skel", me); bpy.context.scene.collection.objects.link(sk); only(sk)
m = sk.modifiers.new("skin", "SKIN"); m.use_smooth_shade = True
for i, sv in enumerate(me.skin_vertices[0].data): sv.radius = (rad[i], rad[i]); sv.use_root = (i == 0)
bpy.ops.object.modifier_apply(modifier="skin")
base_faces = len(sk.data.polygons); log("skin faces", base_faces)
lvl = max(0, round(math.log(max(1.0, TARGET / base_faces), 4)))
if lvl:
    s = sk.modifiers.new("sub", "SUBSURF"); s.levels = lvl; bpy.ops.object.modifier_apply(modifier="sub")
for it in range(3):
    w = sk.modifiers.new("sw", "SHRINKWRAP"); w.target = orig
    if it == 0 and MODE == "rays":
        w.wrap_method = "PROJECT"; w.use_negative_direction = True; w.use_positive_direction = True; w.project_limit = SIZE * 0.3
    else: w.wrap_method = "NEAREST_SURFACEPOINT"
    bpy.ops.object.modifier_apply(modifier="sw")
    if it < 2:
        c = sk.modifiers.new("sm", "SMOOTH"); c.factor = 0.5; c.iterations = 4; bpy.ops.object.modifier_apply(modifier="sm")
secs = time.time() - t0


def evaluate(o, key, secs, note):
    v, f = tri_arrays(o); cb = bvh_of(v, f)
    acc = dists(sample(v, f, NS), obvh); cmp_ = dists(opts, cb)
    r = topo(o); r.update(time_s=round(secs, 1), note=note, acc_mean_pct=round(float(acc.mean()) / DIAG * 100, 4), acc_p95_pct=round(float(np.percentile(acc, 95)) / DIAG * 100, 4),
                          cmp_mean_pct=round(float(cmp_.mean()) / DIAG * 100, 4), cmp_p95_pct=round(float(np.percentile(cmp_, 95)) / DIAG * 100, 4))
    r["chamfer_pct"] = round((r["acc_mean_pct"] + r["cmp_mean_pct"]) / 2, 4); res["variants"][key] = r; log(key, json.dumps(r))


evaluate(sk, "skin_shrinkwrap", secs, f"skin base {base_faces} faces, subdiv {lvl}, 3x shrinkwrap + smooth")
only(sk); bpy.ops.wm.obj_export(filepath=os.path.join(OUT, "skin_shrinkwrap.obj"), export_selected_objects=True, export_materials=False, export_uv=False, export_normals=False)
json.dump(res, open(os.path.join(OUT, "metrics.json"), "w"), indent=1)

# ---------- renders: skeleton over ghost mesh, result wire ----------
sc = bpy.context.scene
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in eng else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x = 900; sc.render.resolution_y = 900
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.4
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun); sun.data.energy = 3.0


def mat(name, col, alpha=1.0):
    mm = bpy.data.materials.new(name); mm.use_nodes = True; b = mm.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Alpha"].default_value = alpha
    if alpha < 1:
        try: mm.surface_render_method = "BLENDED"
        except Exception: mm.blend_method = "BLEND"
    return mm


clay = mat("clay", (0.62, 0.62, 0.66)); ink = mat("ink", (0.02, 0.02, 0.05)); ghost = mat("ghost", (0.6, 0.6, 0.65), 0.25); red = mat("red", (0.9, 0.1, 0.05))
# skeleton as thin tubes
sme = bpy.data.meshes.new("skelviz"); sme.from_pydata([joints[k][:] for k in names], [(names.index(p), names.index(c)) for p, c in edges], [])
sv = bpy.data.objects.new("skelviz", sme); sc.collection.objects.link(sv); only(sv)
mm = sv.modifiers.new("skin", "SKIN")
for x in sme.skin_vertices[0].data: x.radius = (SIZE * 0.006, SIZE * 0.006)
sv.data.materials.append(red)
C = Vector(((mn + mx) / 2).tolist())
for o in bpy.data.objects:
    if o.type in ("MESH", "ARMATURE"): o.hide_render = True


def shot(path, az, el, scale=1.15, off=0.0):
    d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    cam.data.ortho_scale = SIZE * scale; cc = C + Vector((0, 0, SIZE * off))
    cam.location = cc + d * SIZE * 3; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sun.rotation_euler = Vector((-d.x - 0.3, -d.y + 0.2, -d.z - 0.6)).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)


orig.data.materials.clear(); orig.data.materials.append(ghost); orig.hide_render = False; sv.hide_render = False
shot(os.path.join(OUT, "skeleton_a.png"), 35, 18); shot(os.path.join(OUT, "skeleton_top.png"), 0, 89)
orig.hide_render = True; sv.hide_render = True
sk.hide_render = False; sk.data.materials.clear(); sk.data.materials.append(clay); sk.data.materials.append(ink)
wf = sk.modifiers.new("wf", "WIREFRAME"); wf.thickness = SIZE * 0.0016; wf.use_replace = False; wf.material_offset = 1
shot(os.path.join(OUT, "result_a.png"), 35, 18); shot(os.path.join(OUT, "result_zoom.png"), 35, 18, 0.42, 0.1); shot(os.path.join(OUT, "result_b.png"), 215, 18)
log("DONE")
