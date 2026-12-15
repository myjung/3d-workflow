# blender -b -P nedo_to_blender.py -- <rollout.npz> <out_dir>
# Bridges a NeDO rollout into Blender: meshes + PC2 point caches driven by Mesh Cache modifiers, saved as .blend.
import bpy, sys, os, struct, math
import numpy as np
from mathutils import Vector
npz, out = sys.argv[sys.argv.index("--") + 1:][:2]; os.makedirs(out, exist_ok=True)
d = np.load(npz, allow_pickle=False)
conv = lambda p: np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1).astype(np.float32)  # Y-up -> Z-up
fps = round(1.0 / float(np.diff(d["times"]).mean()))
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.render.fps = fps; sc.frame_start = 1


def add(name, pos, faces, color):
    pos = conv(pos); n = len(pos)
    me = bpy.data.meshes.new(name); me.from_pydata(pos[0].tolist(), [], faces.tolist()); me.update()
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o)
    for p in me.polygons: p.use_smooth = True
    pc = os.path.join(out, name + ".pc2")
    with open(pc, "wb") as f:
        f.write(struct.pack("<12siiffi", b"POINTCACHE2\0", 1, pos.shape[1], 1.0, 1.0, n)); f.write(pos.tobytes())
    m = o.modifiers.new("cache", "MESH_CACHE"); m.cache_format = "PC2"; m.filepath = pc; m.frame_start = 1
    mat = bpy.data.materials.new(name); mat.use_nodes = True; mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1); me.materials.append(mat)
    return o, n


cloth, n = add("nedo_cloth", d["positions"], d["faces"], (0.8, 0.35, 0.15))
if "body_positions" in d.files and d["body_positions"].size: add("nedo_body", d["body_positions"], d["body_faces"], (0.55, 0.55, 0.6))
sc.frame_end = n
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, "nedo_rollout.blend"))
# verification renders
eng = [e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in eng else "BLENDER_EEVEE_NEXT"; sc.render.resolution_x = 640; sc.render.resolution_y = 480
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; w.node_tree.nodes["Background"].inputs[0].default_value = (0.8, 0.8, 0.8, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
dv = Vector((2.0, -3.0, 1.6)).normalized(); cam.location = Vector((0, 0, 0.3)) + dv * 2.6; cam.rotation_euler = (-dv).to_track_quat("-Z", "Y").to_euler()
sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN")); sc.collection.objects.link(sun); sun.data.energy = 3; sun.rotation_euler = (0.6, 0.2, 0.5)
for fr in (1, n // 3, 2 * n // 3, n):
    sc.frame_set(fr); sc.render.filepath = os.path.join(out, f"frame_{fr:04d}.png"); bpy.ops.render.render(write_still=True)
print("[nedo] frames", n, "fps", fps, "cloth verts", d["positions"].shape[1])
