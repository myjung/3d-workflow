# nice -n 19 blender -b -t 4 -P assemble.py
# Task 4: place the separately generated parts with out/fit.json, export assembled GLB, compare with the single-shot drone.
import bpy, bmesh, os, json, math
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

H = os.path.dirname(os.path.abspath(__file__)); I = os.path.join(H, "../02_image_to_3d/out"); OUT = os.path.join(H, "out")
fit = json.load(open(os.path.join(OUT, "fit.json")))
rng = np.random.default_rng(0)


def load(path, name):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
    ms = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    if len(ms) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name
    bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for e in [x for x in bpy.data.objects if x not in before and x.type != "MESH"]: bpy.data.objects.remove(e)
    return o


def arrays(objs):
    V = []; F = []; off = 0
    for o in objs:
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces); mw = o.matrix_world
        V += [(mw @ v.co)[:] for v in bm.verts]; F += [[x.index + off for x in f.verts] for f in bm.faces]; off += len(bm.verts); bm.free()
    return np.array(V), np.array(F)


def sample(v, f, n):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]; area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    idx = rng.choice(len(f), n, p=area / area.sum()); r1 = np.sqrt(rng.random(n))[:, None]; r2 = rng.random(n)[:, None]
    return (1 - r1) * a[idx] + r1 * (1 - r2) * b[idx] + r1 * r2 * c[idx]


def bvh(v, f): return BVHTree.FromPolygons([tuple(x) for x in v], [tuple(int(i) for i in x) for x in f])


bpy.ops.wm.read_factory_settings(use_empty=True)
whole = load(os.path.join(I, "trellis2_codex_p3.glb"), "whole")
src = {}; placed = []
for rn, r in fit.items():
    if r["part"] not in src: src[r["part"]] = load(os.path.join(I, r["part"]), "src_" + rn)
    o = src[r["part"]].copy(); o.data = src[r["part"]].data.copy(); o.name = rn; bpy.context.scene.collection.objects.link(o)
    o.matrix_world = Matrix(r["matrix"])
    if r["reflected"]:
        bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.reverse_faces(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
    placed.append(o)
for o in src.values(): bpy.data.objects.remove(o)

wv, wf = arrays([whole]); av, af = arrays(placed)
mn, mx = wv.min(0), wv.max(0); DIAG = float(np.linalg.norm(mx - mn)); SIZE = float((mx - mn).max())
wb = bvh(wv, wf); ab = bvh(av, af)
d1 = np.array([wb.find_nearest(Vector(p))[3] for p in sample(av, af, 40000)]); d2 = np.array([ab.find_nearest(Vector(p))[3] for p in sample(wv, wf, 40000)])
res = dict(parts=len(placed), assembled_tris=int(len(af)), whole_tris=int(len(wf)),
           asm_to_whole_mean_pct=round(float(d1.mean()) / DIAG * 100, 3), whole_to_asm_mean_pct=round(float(d2.mean()) / DIAG * 100, 3),
           asm_to_whole_p95_pct=round(float(np.percentile(d1, 95)) / DIAG * 100, 3), whole_to_asm_p95_pct=round(float(np.percentile(d2, 95)) / DIAG * 100, 3),
           fits={k: {a: b for a, b in v.items() if a != "matrix"} for k, v in fit.items()})
# gaps / overlaps between neighbours: distance from each rotor and the clamp to the body surface
body = next((o for o in placed if o.name == "body"), None)
if body:
    bv, bf = arrays([body]); bb = bvh(bv, bf); res["min_gap_to_body_pct"] = {}
    for o in placed:
        if o is body: continue
        v, f = arrays([o]); d = [bb.find_nearest(Vector(p))[3] for p in v[rng.choice(len(v), 5000)]]
        res["min_gap_to_body_pct"][o.name] = round(float(min(d)) / DIAG * 100, 3)
json.dump(res, open(os.path.join(OUT, "assembly_metrics.json"), "w"), indent=1); print("[asm]", json.dumps(res), flush=True)

bpy.ops.object.select_all(action="DESELECT")
for o in placed: o.select_set(True)
bpy.context.view_layer.objects.active = placed[0]
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "drone_assembled.glb"), use_selection=True, export_format="GLB", export_image_format="JPEG", export_jpeg_quality=90)

sc = bpy.context.scene
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in eng else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x = 800; sc.render.resolution_y = 800; sc.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun); sun.data.energy = 2.5
C = Vector(((mn + mx) / 2).tolist())


def shots(tag):
    for i, (az, el) in enumerate([(0, 10), (40, 25), (90, 5), (0, 89)]):
        d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
        cam.data.ortho_scale = SIZE * 1.25; cam.location = C + d * SIZE * 3; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = Vector((-d.x - 0.3, -d.y + 0.2, -d.z - 0.6)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(OUT, f"{tag}_{i}.png"); bpy.ops.render.render(write_still=True)


whole.hide_render = False
for o in placed: o.hide_render = True
shots("whole")
whole.hide_render = True
for o in placed: o.hide_render = False
shots("asm")
# colour-coded parts
cols = [(0.9, 0.3, 0.2), (0.2, 0.6, 0.9), (0.3, 0.8, 0.3), (0.9, 0.8, 0.2), (0.7, 0.4, 0.9), (0.6, 0.6, 0.6)]
for o, c in zip(placed, cols):
    m = bpy.data.materials.new(o.name); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1)
    o.data.materials.clear(); o.data.materials.append(m)
shots("parts")
print("[asm] DONE")
