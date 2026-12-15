# nice -n 19 blender -b -t 4 -P run_midpoly.py -- <in.glb> <name>
# Task 2: static hard-surface asset without retopology.
#   path A "direct": clean + collapse-decimate the TRELLIS.2 mesh keeping its UVs/textures (LOD chain)
#   path B "rebake": voxel shell -> decimate -> Smart UV -> bake base color / normal / roughness from the original
# Scores: geometric error vs original, image PSNR of textured renders vs original, topology cleanliness, file size.
import bpy, bmesh, sys, os, json, time, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
INP, NAME = sys.argv[sys.argv.index("--") + 1:][:2]
OUT = os.path.join(HERE, "out", NAME); REN = os.path.join(HERE, "renders", NAME)
for d in (OUT, REN): os.makedirs(d, exist_ok=True)
A_TARGETS = [300000, 100000, 30000, 10000]
B_TARGETS = [30000, 10000]
NS = 40000; rng = np.random.default_rng(0)


def log(*a): print("[midpoly]", *a, flush=True)


def only(o):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o


def dup(o, name):
    n = o.copy(); n.data = o.data.copy(); n.name = name; bpy.context.scene.collection.objects.link(n); return n


def tri_arrays(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces)
    v = np.array([x.co[:] for x in bm.verts], dtype=np.float64).reshape(-1, 3)
    f = np.array([[x.index for x in fa.verts] for fa in bm.faces], dtype=np.int64).reshape(-1, 3)
    bm.free(); return v, f


def sample(v, f, n):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    idx = rng.choice(len(f), n, p=area / area.sum())
    r1 = np.sqrt(rng.random(n))[:, None]; r2 = rng.random(n)[:, None]
    return (1 - r1) * a[idx] + r1 * (1 - r2) * b[idx] + r1 * r2 * c[idx]


def bvh_of(v, f): return BVHTree.FromPolygons([tuple(x) for x in v], [tuple(int(i) for i in x) for x in f])


def dists(pts, bvh): return np.array([bvh.find_nearest(Vector(p))[3] or 0.0 for p in pts])


def topo(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    seen = set(); comps = 0
    for v in bm.verts:
        if v.index in seen: continue
        comps += 1; st = [v]; seen.add(v.index)
        while st:
            x = st.pop()
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen: seen.add(y.index); st.append(y)
    r = dict(verts=len(bm.verts), tris=sum(len(f.verts) - 2 for f in bm.faces),
             nonmanifold_edges=sum(1 for e in bm.edges if len(e.link_faces) > 2), boundary_edges=sum(1 for e in bm.edges if len(e.link_faces) == 1),
             components=comps, degenerate_faces=sum(1 for f in bm.faces if f.calc_area() < 1e-12))
    bm.free(); return r


def drop_crumbs(o, min_diag):
    """delete connected components whose bbox diagonal is below min_diag"""
    bm = bmesh.new(); bm.from_mesh(o.data); seen = set(); kill = []; n = 0
    for v in bm.verts:
        if v.index in seen: continue
        comp = [v]; st = [v]; seen.add(v.index)
        while st:
            x = st.pop()
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen: seen.add(y.index); st.append(y); comp.append(y)
        co = np.array([c.co[:] for c in comp])
        if np.linalg.norm(co.max(0) - co.min(0)) < min_diag: kill += comp; n += 1
    bmesh.ops.delete(bm, geom=kill, context="VERTS"); bm.to_mesh(o.data); bm.free(); return n


# ---------- load ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=INP)
ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
orig = bpy.context.view_layer.objects.active; orig.name = "orig"
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
ov, of = tri_arrays(orig); mn, mx = ov.min(0), ov.max(0); DIAG = float(np.linalg.norm(mx - mn)); SIZE = float((mx - mn).max())
obvh = bvh_of(ov, of); opts = sample(ov, of, NS)
res = {"asset": NAME, "orig": dict(topo(orig), size_mb=round(os.path.getsize(INP) / 1e6, 1)), "variants": {}}
log("orig", res["orig"])
cands = {}


def geo_eval(o, key, secs, note):
    v, f = tri_arrays(o); cb = bvh_of(v, f)
    acc = dists(sample(v, f, NS), obvh); cmp_ = dists(opts, cb)
    r = topo(o); r.update(time_s=round(secs, 1), note=note, acc_mean_pct=round(float(acc.mean()) / DIAG * 100, 4), acc_p95_pct=round(float(np.percentile(acc, 95)) / DIAG * 100, 4),
                          cmp_mean_pct=round(float(cmp_.mean()) / DIAG * 100, 4), cmp_p95_pct=round(float(np.percentile(cmp_, 95)) / DIAG * 100, 4))
    res["variants"][key] = r; cands[key] = o; log(key, r)


def export(o, key):
    only(o); p = os.path.join(OUT, key + ".glb")
    bpy.ops.export_scene.gltf(filepath=p, use_selection=True, export_format="GLB", export_image_format="JPEG", export_jpeg_quality=90)
    res["variants"][key]["size_mb"] = round(os.path.getsize(p) / 1e6, 2)


# ---------- path A: direct decimate, textures kept ----------
t = time.time(); base = dup(orig, "A_clean"); only(base)
bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.remove_doubles(threshold=SIZE * 1e-5); bpy.ops.mesh.delete_loose(); bpy.ops.object.mode_set(mode="OBJECT")
crumbs = drop_crumbs(base, SIZE * 0.01)
geo_eval(base, "A_clean", time.time() - t, f"merge doubles, {crumbs} crumbs (<1% size) removed, no decimation"); export(base, "A_clean")
for tgt in A_TARGETS:
    t = time.time(); o = dup(base, f"A_{tgt // 1000}k"); only(o)
    m = o.modifiers.new("d", "DECIMATE"); m.ratio = tgt / res["variants"]["A_clean"]["tris"]; bpy.ops.object.modifier_apply(modifier="d")
    geo_eval(o, o.name, time.time() - t, "collapse decimate, original UV + 4K textures"); export(o, o.name)

# ---------- path B: shell + decimate + rebake ----------
sc = bpy.context.scene
sc.render.engine = "CYCLES"; sc.cycles.samples = 4; sc.cycles.use_denoising = False
try:
    cp = bpy.context.preferences.addons["cycles"].preferences; cp.compute_device_type = "OPTIX"; cp.get_devices()
    for d in cp.devices: d.use = d.type != "CPU"
    sc.cycles.device = "GPU"
except Exception as e: log("GPU setup failed, CPU bake", repr(e))
t = time.time(); shell = dup(orig, "shell"); shell.data.materials.clear(); only(shell)
shell.data.remesh_voxel_size = SIZE / 320; bpy.ops.object.voxel_remesh()
bpy.ops.mesh.separate(type="LOOSE"); parts = list(bpy.context.selected_objects); vols = []
for p in parts:
    bm = bmesh.new(); bm.from_mesh(p.data); vols.append(bm.calc_volume(signed=True)); bm.free()
keep = [p for p, v in zip(parts, vols) if v > max(vols) * 0.002]
for p in parts:
    if p not in keep: bpy.data.objects.remove(p, do_unlink=True)
bpy.ops.object.select_all(action="DESELECT")
for p in keep: p.select_set(True)
bpy.context.view_layer.objects.active = keep[0]
if len(keep) > 1: bpy.ops.object.join()
shell = bpy.context.view_layer.objects.active; shell.name = "shell"; shell_t = time.time() - t
omat = orig.data.materials[0]; ont = omat.node_tree; bsdf = next(n for n in ont.nodes if n.type == "BSDF_PRINCIPLED")
for tgt in B_TARGETS:
    t = time.time(); o = dup(shell, f"B_{tgt // 1000}k"); only(o)
    m = o.modifiers.new("d", "DECIMATE"); m.ratio = tgt / sum(len(p.vertices) - 2 for p in o.data.polygons); m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.003); bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth()
    mat = bpy.data.materials.new(o.name); mat.use_nodes = True; nt = mat.node_tree; b = nt.nodes["Principled BSDF"]; o.data.materials.append(mat)
    imgs = {}
    for kind, btype, cs in (("basecolor", "DIFFUSE", "sRGB"), ("normal", "NORMAL", "Non-Color"), ("roughness", "ROUGHNESS", "Non-Color")):
        img = bpy.data.images.new(f"{o.name}_{kind}", 2048, 2048, alpha=False); img.colorspace_settings.name = cs
        node = nt.nodes.new("ShaderNodeTexImage"); node.image = img; nt.nodes.active = node; imgs[kind] = node
        saved = [(l.from_socket, l.to_socket) for l in bsdf.inputs["Metallic"].links]
        if btype == "DIFFUSE":
            for l in list(bsdf.inputs["Metallic"].links): ont.links.remove(l)
            mv = bsdf.inputs["Metallic"].default_value; bsdf.inputs["Metallic"].default_value = 0.0
        bpy.ops.object.select_all(action="DESELECT"); orig.select_set(True); o.select_set(True); bpy.context.view_layer.objects.active = o
        kw = dict(type=btype, use_selected_to_active=True, cage_extrusion=SIZE * 0.01, max_ray_distance=SIZE * 0.03, margin=8)
        if btype == "DIFFUSE": kw["pass_filter"] = {"COLOR"}
        bpy.ops.object.bake(**kw)
        if btype == "DIFFUSE":
            bsdf.inputs["Metallic"].default_value = mv
            for a, c in saved: ont.links.new(a, c)
        img.pack()
    nt.links.new(imgs["basecolor"].outputs["Color"], b.inputs["Base Color"]); nt.links.new(imgs["roughness"].outputs["Color"], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(imgs["normal"].outputs["Color"], nm.inputs["Color"]); nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    geo_eval(o, o.name, time.time() - t + shell_t, "voxel shell + decimate + Smart UV + 2K bake (base color, normal, roughness)"); export(o, o.name)
bpy.data.objects.remove(shell, do_unlink=True)

# ---------- renders: textured + wire, PSNR vs original ----------
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in eng else "BLENDER_EEVEE_NEXT"
R = 768; sc.render.resolution_x = R; sc.render.resolution_y = R; sc.view_settings.view_transform = "Standard"
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun); sun.data.energy = 2.5
C = Vector(((mn + mx) / 2).tolist()); cands["orig"] = orig
VIEWS = (("v0", 1.15, 35, 18, 0.0), ("v1", 1.15, 200, 10, 0.0), ("zoom", 0.4, 35, 18, 0.2))


def shots(o, key, suffix=""):
    out = {}
    for tag, scale, az, el, off in VIEWS:
        d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
        cam.data.ortho_scale = SIZE * scale; cc = C + Vector((0, 0, SIZE * off))
        cam.location = cc + d * SIZE * 3; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = Vector((-d.x - 0.3, -d.y + 0.2, -d.z - 0.6)).to_track_quat("-Z", "Y").to_euler()
        p = os.path.join(REN, f"{key}_{tag}{suffix}.png"); sc.render.filepath = p; bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(p); out[tag] = np.array(im.pixels[:], dtype=np.float32).reshape(R, R, 4)[:, :, :3]; bpy.data.images.remove(im)
    return out


for o in cands.values(): o.hide_render = True
ref = None
for key in ["orig"] + [k for k in cands if k != "orig"]:
    o = cands[key]; o.hide_render = False; px = shots(o, key)
    if key == "orig": ref = px
    else:
        ps = [10 * math.log10(1.0 / max(1e-9, float(((px[t_] - ref[t_]) ** 2).mean()))) for t_ in px]
        res["variants"][key]["psnr_db"] = round(sum(ps) / len(ps), 2); res["variants"][key]["psnr_zoom_db"] = round(ps[-1], 2)
    o.hide_render = True
# wire tiles
clay = bpy.data.materials.new("clay"); clay.use_nodes = True; clay.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.62, 0.62, 0.66, 1)
ink = bpy.data.materials.new("ink"); ink.use_nodes = True; ink.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.02, 0.05, 1)
VIEWS = (("zoom", 0.4, 35, 18, 0.2),)
for key, o in cands.items():
    if key == "orig": continue
    o.hide_render = False; o.data.materials.clear(); o.data.materials.append(clay); o.data.materials.append(ink)
    m = o.modifiers.new("wf", "WIREFRAME"); m.thickness = SIZE * 0.0008; m.use_replace = False; m.material_offset = 1
    shots(o, key, "_wire"); o.hide_render = True
json.dump(res, open(os.path.join(OUT, "metrics.json"), "w"), indent=1)
log("DONE")
