# blender -b -P render_glb.py -- <in.glb> <out_prefix>
# Renders textured (front, 3/4, side, back) + clay views into one contact sheet and writes mesh stats JSON.
import bpy, sys, math, json, os, bmesh
from mathutils import Vector
inp, outp = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=inp)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
stats = {"file": os.path.basename(inp), "size_mb": round(os.path.getsize(inp) / 1e6, 1), "objects": len(meshes), "verts": 0, "tris": 0, "materials": [], "textures": []}
mn = Vector((1e9,) * 3); mx = Vector((-1e9,) * 3); nonman = 0; islands = 0
for o in meshes:
    bm = bmesh.new(); bm.from_mesh(o.data)
    stats["verts"] += len(bm.verts); stats["tris"] += sum(len(f.verts) - 2 for f in bm.faces)
    nonman += sum(1 for e in bm.edges if not e.is_manifold)
    seen = set()
    for v in bm.verts:
        if v.index in seen: continue
        islands += 1; stack = [v]; seen.add(v.index)
        while stack:
            x = stack.pop()
            for e in x.link_edges:
                y = e.other_vert(x)
                if y.index not in seen: seen.add(y.index); stack.append(y)
    bm.free()
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        mn = Vector(map(min, mn, w)); mx = Vector(map(max, mx, w))
    for m in o.data.materials:
        if m and m.name not in stats["materials"]:
            stats["materials"].append(m.name)
            for n in (m.node_tree.nodes if m.node_tree else []):
                if n.type == "TEX_IMAGE" and n.image: stats["textures"].append(f"{n.image.name} {n.image.size[0]}x{n.image.size[1]}")
stats["non_manifold_edges"] = nonman; stats["connected_components"] = islands
stats["bbox_size"] = [round(v, 3) for v in (mx - mn)]
json.dump(stats, open(outp + "_stats.json", "w"), indent=1); print("STATS", json.dumps(stats))
c = (mn + mx) / 2; size = max(mx - mn)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
sc.render.resolution_x = 640; sc.render.resolution_y = 800; sc.render.film_transparent = False
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.75, 0.75, 1); w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = "ORTHO"; cam.data.ortho_scale = size * 1.12
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun); sun.data.energy = 2.0
clay = bpy.data.materials.new("clay"); clay.use_nodes = True
clay.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.6, 0.6, 0.62, 1)
clay.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.6
orig = {o.name: list(o.data.materials) for o in meshes}
def shot(az, el, path):
    d = Vector((math.sin(math.radians(az)) * math.cos(math.radians(el)), -math.cos(math.radians(az)) * math.cos(math.radians(el)), math.sin(math.radians(el))))
    cam.location = c + d * size * 3; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    sun.rotation_euler = (Vector((-d.x - 0.3, -d.y + 0.2, -d.z - 0.6))).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)
paths = []
for i, (az, el) in enumerate([(0, 0), (40, 15), (90, 0), (180, 0)]):
    p = f"{outp}_tex{i}.png"; shot(az, el, p); paths.append(p)
for o in meshes:
    o.data.materials.clear(); o.data.materials.append(clay)
w.node_tree.nodes["Background"].inputs[1].default_value = 0.25; sun.data.energy = 3.5
for i, (az, el) in enumerate([(0, 0), (40, 15), (180, 0)]):
    p = f"{outp}_clay{i}.png"; shot(az, el, p); paths.append(p)
# wireframe close-up of the upper body
for o in meshes:
    m = o.modifiers.new("wf", "WIREFRAME"); m.thickness = size * 0.0006; m.use_replace = False
cam.data.ortho_scale = size * 0.35; c = c + Vector((0, 0, size * 0.33)); p = f"{outp}_wire.png"; shot(0, 0, p); paths.append(p)
imgs = [bpy.data.images.load(p) for p in paths]
import numpy as np
W, H = 640, 800; sheet = np.zeros((H * 2, W * 4, 4), dtype=np.float32)
for i, im in enumerate(imgs):
    a = np.array(im.pixels[:], dtype=np.float32).reshape(H, W, 4); r = 1 - i // 4; sheet[r * H:(r + 1) * H, (i % 4) * W:(i % 4 + 1) * W] = a
out = bpy.data.images.new("sheet", W * 4, H * 2); out.pixels = sheet.ravel().tolist()
out.filepath_raw = outp + "_sheet.png"; out.file_format = "PNG"; out.save()
for p in paths: os.remove(p)
