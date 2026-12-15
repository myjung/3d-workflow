# nice -n 19 blender -b -t 4 -P run_asset.py -- <in.glb> <asset_name> [target_quads] [methods csv]
# Task 1 baseline: prep (voxel shell) -> decimate / QuadriFlow / Instant Meshes / QuadWild -> metrics + wire tiles.
import bpy, bmesh, sys, os, json, time, math, subprocess, shutil, glob
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
args = sys.argv[sys.argv.index("--") + 1:]
INP, NAME = args[0], args[1]
TARGET = int(args[2]) if len(args) > 2 else 10000
METHODS = (args[3] if len(args) > 3 else "decimate,quadriflow,instantmeshes,quadwild").split(",")
THREADS = os.environ.get("RETOPO_THREADS", "4")
WORK = os.path.join(HERE, "work", NAME); OUT = os.path.join(HERE, "out", NAME); REN = os.path.join(HERE, "renders", NAME)
for d in (WORK, OUT, REN): os.makedirs(d, exist_ok=True)
IM = os.path.join(HERE, "dl/im/Instant Meshes"); QW = os.path.join(HERE, "dl/qw")
NS = 40000
rng = np.random.default_rng(0)


def log(*a): print("[retopo]", *a, flush=True)


def only(o):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o


def tri_arrays(o):
    """world-space verts and triangle index array of an object (evaluated, triangulated copy)."""
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.ensure_lookup_table()
    mw = o.matrix_world
    v = np.array([mw @ x.co for x in bm.verts], dtype=np.float64).reshape(-1, 3)
    f = np.array([[x.index for x in fa.verts] for fa in bm.faces], dtype=np.int64).reshape(-1, 3)
    bm.free(); return v, f


def sample(v, f, n):
    a, b, c = v[f[:, 0]], v[f[:, 1]], v[f[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    idx = rng.choice(len(f), n, p=area / area.sum())
    r1 = np.sqrt(rng.random(n))[:, None]; r2 = rng.random(n)[:, None]
    return (1 - r1) * a[idx] + r1 * (1 - r2) * b[idx] + r1 * r2 * c[idx], float(area.sum())


def bvh_of(v, f): return BVHTree.FromPolygons([tuple(x) for x in v], [tuple(int(i) for i in x) for x in f])


def dists(pts, bvh):
    out = np.empty(len(pts))
    for i, p in enumerate(pts):
        r = bvh.find_nearest(Vector(p)); out[i] = r[3] if r[3] is not None else np.nan
    return out


def topo(o):
    bm = bmesh.new(); bm.from_mesh(o.data)
    nf = len(bm.faces); tri = sum(1 for f in bm.faces if len(f.verts) == 3); quad = sum(1 for f in bm.faces if len(f.verts) == 4)
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2 or len(e.link_faces) == 0)
    bound = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    reg = 4 if quad >= tri else 6
    interior = [v for v in bm.verts if v.link_edges and not v.is_boundary]
    irr = sum(1 for v in interior if len(v.link_edges) != reg)
    hi = sum(1 for v in interior if len(v.link_edges) >= reg + 2 or len(v.link_edges) <= max(2, reg - 2))
    dev = []
    for f in bm.faces:
        if len(f.verts) == 4:
            for l in f.loops: dev.append(abs(math.degrees(l.calc_angle()) - 90))
    seen = set(); comps = 0
    for v in bm.verts:
        if v.index in seen: continue
        comps += 1; st = [v]; seen.add(v.index)
        while st:
            x = st.pop()
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen: seen.add(y.index); st.append(y)
    r = dict(verts=len(bm.verts), faces=nf, tris=tri, quads=quad, ngons=nf - tri - quad, tri_equiv=sum(len(f.verts) - 2 for f in bm.faces),
             quad_ratio=round(quad / max(nf, 1), 4), nonmanifold_edges=nonman, boundary_edges=bound, components=comps,
             regular_valence=reg, irregular_verts=irr, irregular_ratio=round(irr / max(len(interior), 1), 4), extreme_poles=hi,
             quad_angle_dev_mean=round(float(np.mean(dev)), 2) if dev else None,
             quad_angle_dev_p95=round(float(np.percentile(dev, 95)), 2) if dev else None)
    bm.free(); return r


def import_obj(p, name):
    bpy.ops.wm.obj_import(filepath=p); o = bpy.context.selected_objects[0]; o.name = name; return o


def export_obj(o, p):
    only(o); bpy.ops.wm.obj_export(filepath=p, export_selected_objects=True, export_materials=False, export_uv=False, export_normals=False)


def dup(o, name):
    n = o.copy(); n.data = o.data.copy(); n.name = name; bpy.context.scene.collection.objects.link(n); return n


# ---------- load original ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=INP)
ms = [o for o in bpy.context.scene.objects if o.type == "MESH"]
bpy.ops.object.select_all(action="DESELECT")
for o in ms: o.select_set(True)
bpy.context.view_layer.objects.active = ms[0]
if len(ms) > 1: bpy.ops.object.join()
orig = bpy.context.view_layer.objects.active; orig.name = "orig"
bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
ov, of = tri_arrays(orig)
mn, mx = ov.min(0), ov.max(0); DIAG = float(np.linalg.norm(mx - mn)); SIZE = float((mx - mn).max())
obvh = bvh_of(ov, of); opts, oarea = sample(ov, of, NS)
log(NAME, "orig tris", len(of), "diag", round(DIAG, 3))
results = {"asset": NAME, "input": os.path.basename(INP), "target_quads": TARGET, "diag": DIAG, "orig": topo(orig), "methods": {}}

# ---------- prep: voxel shell, drop cavities and crumbs, decimate to remesher input ----------
t0 = time.time()
prep_path = os.path.join(WORK, "prep.obj")
if os.path.exists(prep_path) and not os.environ.get("RETOPO_FORCE_PREP"):
    prep = import_obj(prep_path, "prep")
else:
    prep = dup(orig, "prep"); prep.data.materials.clear(); only(prep)
    prep.data.remesh_voxel_size = SIZE / float(os.environ.get("RETOPO_VOXEL_RES", "320")); prep.data.remesh_voxel_adaptivity = 0.0
    bpy.ops.object.voxel_remesh()
    bpy.ops.mesh.separate(type="LOOSE")
    parts = list(bpy.context.selected_objects)
    vols = []
    for p in parts:
        bm = bmesh.new(); bm.from_mesh(p.data); vols.append(bm.calc_volume(signed=True)); bm.free()
    vmax = max(vols); keep = [p for p, v in zip(parts, vols) if v > vmax * 0.002]
    for p in parts:
        if p not in keep: bpy.data.objects.remove(p, do_unlink=True)
    bpy.ops.object.select_all(action="DESELECT")
    for p in keep: p.select_set(True)
    bpy.context.view_layer.objects.active = keep[0]
    if len(keep) > 1: bpy.ops.object.join()
    prep = bpy.context.view_layer.objects.active; prep.name = "prep"
    log("prep parts", len(parts), "kept", len(keep), "faces", len(prep.data.polygons))
    m = prep.modifiers.new("d", "DECIMATE"); m.ratio = min(1.0, 80000 / max(1, sum(len(p.vertices) - 2 for p in prep.data.polygons)))
    m.use_collapse_triangulate = True
    bpy.ops.object.modifier_apply(modifier="d")
    export_obj(prep, prep_path)
pv, pf = tri_arrays(prep); ppts, _ = sample(pv, pf, NS)
results["prep_time"] = round(time.time() - t0, 1)


def evaluate(o, key, secs, note=""):
    v, f = tri_arrays(o)
    if len(f) == 0: results["methods"][key] = {"failed": True, "note": "empty"}; return
    cpts, area = sample(v, f, NS); cb = bvh_of(v, f)
    d_acc = dists(cpts, obvh)      # candidate -> original surface (accuracy)
    d_cmp = dists(ppts, cb)        # outer shell -> candidate (completeness)
    r = topo(o)
    r.update(time_s=round(secs, 1), note=note,
             acc_mean_pct=round(float(np.nanmean(d_acc)) / DIAG * 100, 4), acc_p95_pct=round(float(np.nanpercentile(d_acc, 95)) / DIAG * 100, 4),
             cmp_mean_pct=round(float(np.nanmean(d_cmp)) / DIAG * 100, 4), cmp_p95_pct=round(float(np.nanpercentile(d_cmp, 95)) / DIAG * 100, 4),
             hausdorff_pct=round(float(max(np.nanmax(d_acc), np.nanmax(d_cmp))) / DIAG * 100, 3))
    r["chamfer_pct"] = round((r["acc_mean_pct"] + r["cmp_mean_pct"]) / 2, 4)
    results["methods"][key] = r; log(key, json.dumps(r))


evaluate(prep, "prep", results["prep_time"], "voxel shell + decimate 80k tris (remesher input)")


def run(cmd, timeout, cwd=None):
    t = time.time()
    try:
        p = subprocess.run(["nice", "-n", "19"] + cmd, cwd=cwd, timeout=timeout, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        return p.returncode, p.stdout[-3000:], time.time() - t
    except subprocess.TimeoutExpired as e:
        return -9, "TIMEOUT", time.time() - t


cands = {"prep": prep}
for mth in METHODS:
    try:
        if mth == "decimate":
            t = time.time(); o = dup(prep, mth); only(o)
            m = o.modifiers.new("d", "DECIMATE"); m.ratio = (TARGET * 2) / len(pf); bpy.ops.object.modifier_apply(modifier="d")
            evaluate(o, mth, time.time() - t, "collapse to 2x target tris"); cands[mth] = o
        elif mth == "quadriflow":
            t = time.time(); o = dup(prep, mth); only(o)
            qf = lambda: bpy.ops.object.quadriflow_remesh(mode="FACES", target_faces=TARGET, use_mesh_symmetry=False, use_preserve_sharp=False, use_preserve_boundary=False, seed=0)
            qf(); note = "Blender built-in"
            if len(o.data.polygons) == len(prep.data.polygons):  # QuadriFlow refused (non-manifold vertex): re-voxelize and retry
                o.data.remesh_voxel_size = SIZE / 200; bpy.ops.object.voxel_remesh(); qf(); note += ", retried on voxel SIZE/200 input"
            if len(o.data.polygons) > TARGET * 4: raise RuntimeError("QuadriFlow refused the mesh (not manifold)")
            evaluate(o, mth, time.time() - t, note); cands[mth] = o
        elif mth == "instantmeshes":
            outp = os.path.join(WORK, "im.obj")
            if os.path.exists(outp): os.remove(outp)
            # pure-quad output is subdivided once, so ask for target/4 vertices (-v counts pre-subdivision verts)
            rc, lg, secs = run([IM, "-o", outp, "-t", THREADS, "-d", "-r", "4", "-p", "4", "-v", str(max(200, TARGET // 4)), "-S", "2", prep_path], 900)
            if os.path.exists(outp):
                o = import_obj(outp, mth); evaluate(o, mth, secs, "pure quad, deterministic"); cands[mth] = o
            else: results["methods"][mth] = {"failed": True, "note": lg[-400:]}; log(mth, "FAILED", lg[-400:])
        elif mth.startswith("quadwild"):
            qd = os.path.join(WORK, mth); shutil.rmtree(qd, ignore_errors=True); os.makedirs(qd)
            src = os.path.join(qd, "m.obj"); shutil.copy(prep_path, src)
            setup = "basic_setup_Organic.txt" if mth.endswith("_org") else "basic_setup.txt"
            rc1, lg1, s1 = run(["./quadwild", src, "2", "config/prep_config/" + setup], 480, cwd=QW)
            p0 = os.path.join(qd, "m_rem_p0.obj"); secs = s1; lg = lg1
            if os.path.exists(p0):
                rc2, lg, s2 = run(["./quad_from_patches", p0, "1", "config/main_config/flow.txt"], 480, cwd=QW); secs += s2
            find = lambda: sorted(glob.glob(os.path.join(qd, "*quadrangulation_smooth.obj"))) or sorted(glob.glob(os.path.join(qd, "*quadrangulation.obj")))
            res = find(); scale = 1.0
            if res:  # second pass: rescale quad size to hit the target face count
                nq = sum(1 for l in open(res[0]) if l.startswith("f "))
                scale = round(math.sqrt(nq / TARGET), 3)
                if abs(scale - 1) > 0.1:
                    cfg = open(os.path.join(QW, "config/main_config/flow.txt")).read().replace("scaleFact 1", "scaleFact %s" % scale)
                    open(os.path.join(QW, "config/main_config/flow_%s_%s.txt" % (NAME, mth)), "w").write(cfg)
                    for r_ in glob.glob(os.path.join(qd, "*quadrangulation*")): os.remove(r_)
                    rc2, lg, s3 = run(["./quad_from_patches", p0, "1", "config/main_config/flow_%s_%s.txt" % (NAME, mth)], 480, cwd=QW); secs += s3
                    res = find()
            if res:
                shutil.copy(res[0], os.path.join(WORK, mth + ".obj")); o = import_obj(res[0], mth); evaluate(o, mth, secs, "bimdf v0.0.2 %s + flow.txt scaleFact %s" % (setup, scale)); cands[mth] = o
            else: results["methods"][mth] = {"failed": True, "time_s": round(secs, 1), "note": lg[-400:]}; log(mth, "FAILED", lg[-400:])
    except Exception as e:
        results["methods"][mth] = {"failed": True, "note": repr(e)}; log(mth, "EXC", repr(e))

mp = os.path.join(OUT, "metrics.json")
if os.path.exists(mp):  # merge with earlier runs of other methods
    old = json.load(open(mp))["methods"]; old.update(results["methods"]); results["methods"] = old
json.dump(results, open(mp, "w"), indent=1)
for k, o in cands.items():
    if k != "prep": export_obj(o, os.path.join(OUT, k + ".obj"))

# ---------- wire tiles ----------
sc = bpy.context.scene
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in eng else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x = 720; sc.render.resolution_y = 720
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = "ORTHO"
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun); sun.data.energy = 3.0
clay = bpy.data.materials.new("clay"); clay.use_nodes = True
clay.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.62, 0.62, 0.66, 1)
ink = bpy.data.materials.new("ink"); ink.use_nodes = True
ink.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.02, 0.02, 0.05, 1)
C = Vector(((mn + mx) / 2).tolist())
cands["orig"] = orig
for o in cands.values(): o.hide_render = True
for k, o in cands.items():
    o.hide_render = False; o.data.materials.clear(); o.data.materials.append(clay)
    if k != "orig":
        o.data.materials.append(ink); m = o.modifiers.new("wf", "WIREFRAME"); m.thickness = SIZE * 0.0016; m.use_replace = False; m.material_offset = 1
    for tag, scale, az, el, off in (("full", 1.15, 35, 18, 0.0), ("zoom", 0.42, 35, 18, 0.2)):
        d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
        cam.data.ortho_scale = SIZE * scale; cc = C + Vector((0, 0, SIZE * off))
        cam.location = cc + d * SIZE * 3; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        sun.rotation_euler = Vector((-d.x - 0.3, -d.y + 0.2, -d.z - 0.6)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(REN, f"{k}_{tag}.png"); bpy.ops.render.render(write_still=True)
    o.hide_render = True
log("DONE", NAME)
