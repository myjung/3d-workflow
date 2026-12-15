#!/usr/bin/env python3
"""Headless local image-to-3D via ComfyUI native templates.
usage: gen_3d.py <pixal3d|trellis2|hunyuan21> <image> <out.glb> [seed]
       gen_3d.py pixal3d_mv <front> <left> <back> <right> <out.glb> [seed]"""
import json, os, subprocess, sys, time, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ui2api import convert
URL = "http://127.0.0.1:8188"
TPL = os.path.expanduser("~/Projects/ai/ComfyUI/.venv/lib/python3.13/site-packages/comfyui_workflow_templates_json/templates/")
def upload(path):
    r = subprocess.run(["curl", "-s", "--form", f"image=@{path}", "--form-string", "overwrite=true", URL + "/upload/image"], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)["name"]
def post(path, data):
    r = urllib.request.Request(URL + path, json.dumps(data).encode(), {"Content-Type": "application/json"})
    try: return json.load(urllib.request.urlopen(r))
    except urllib.error.HTTPError as e: sys.exit("HTTP %s: %s" % (e.code, e.read().decode()[:3000]))
def trellis_family(mode, imgs, seed):
    oi = json.load(urllib.request.urlopen(URL + "/object_info"))
    mv = mode == "pixal3d_mv"
    wf = json.load(open(TPL + ("3d_pixal3d_multi_views.json" if mv else "3d_pixal3d_trellis2_image_to_model.json")))
    g = convert(wf, oi, drop_types=("Preview3DAdvanced", "Save3DAdvanced", "RenderUVAtlas"))
    if mv:
        for nid, img in zip(("338", "341", "342", "345"), imgs):  # front, left, back, right crops -> direct loads
            g[nid] = {"class_type": "LoadImage", "inputs": {"image": upload(img)}}
        del g["364"]
        g["319"]["inputs"]["unet_name"] = "pixal3d_multiview_bf16.safetensors"
        final = "285"
    else:
        g["122"]["inputs"]["image"] = upload(imgs[0])
        g["316"]["inputs"]["value"] = (mode == "trellis2")  # false = Pixal3D, true = TRELLIS.2
        g["319"]["inputs"]["unet_name"] = "pixal3d_bf16.safetensors"
        g["40"]["inputs"]["unet_name"] = "trellis_2_bf16.safetensors"
        final = "285"
    if os.environ.get("TRELLIS_RES"):  # lower the shape upsample target when VRAM is tight (default 1536)
        for n in g.values():
            if n["class_type"] == "Trellis2UpsampleStage": n["inputs"]["target_resolution"] = int(os.environ["TRELLIS_RES"])
    for n in g.values():
        if n["class_type"] == "KSampler": n["inputs"]["seed"] = seed
    # drop pure preview leaves that have no consumers
    used = {v[0] for n in g.values() for v in n["inputs"].values() if isinstance(v, list)}
    for k in [k for k, n in g.items() if n["class_type"] in ("PreviewImage", "MaskPreview") and k not in used]: del g[k]
    g["900"] = {"class_type": "SaveGLB", "inputs": {"mesh": [final, 0], "filename_prefix": f"3d_test/{mode}"}}
    return g, "900"
def hunyuan(img, seed):
    g = {
      "1": {"class_type": "ImageOnlyCheckpointLoader", "inputs": {"ckpt_name": "hunyuan_3d_v2.1.safetensors"}},
      "2": {"class_type": "LoadImage", "inputs": {"image": upload(img)}},
      "20": {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": "birefnet.safetensors"}},
      "21": {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["20", 0], "image": ["2", 0]}},
      "22": {"class_type": "ImageCropToMask", "inputs": {"images": ["2", 0], "masks": ["21", 0], "width": 1024, "height": 1024, "pad_factor": 1.1, "grow_mask": 0, "background": "#ffffff"}},
      "3": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 1.0, "sampling": "flow"}},
      "13": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["1", 1], "image": ["22", 0], "crop": "center"}},
      "6": {"class_type": "Hunyuan3Dv2Conditioning", "inputs": {"clip_vision_output": ["13", 0]}},
      "4": {"class_type": "EmptyLatentHunyuan3Dv2", "inputs": {"resolution": 4096, "batch_size": 1}},
      "7": {"class_type": "KSampler", "inputs": {"model": ["3", 0], "positive": ["6", 0], "negative": ["6", 1], "latent_image": ["4", 0],
            "seed": seed, "steps": 30, "cfg": 5.0, "sampler_name": "euler", "scheduler": "normal", "denoise": 1.0}},
      "8": {"class_type": "VAEDecodeHunyuan3D", "inputs": {"samples": ["7", 0], "vae": ["1", 2], "num_chunks": 8000, "octree_resolution": 256}},
      "9": {"class_type": "VoxelToMesh", "inputs": {"voxel": ["8", 0], "algorithm": "surface net", "threshold": 0.6}},
      "900": {"class_type": "SaveGLB", "inputs": {"mesh": ["9", 0], "filename_prefix": "3d_test/hunyuan21"}},
    }
    return g, "900"
def main():
    mode = sys.argv[1]; n = 4 if mode == "pixal3d_mv" else 1
    imgs = sys.argv[2:2 + n]; out = sys.argv[2 + n]; seed = int(sys.argv[3 + n]) if len(sys.argv) > 3 + n else 42
    g, save = hunyuan(imgs[0], seed) if mode == "hunyuan21" else trellis_family(mode, imgs, seed)
    json.dump(g, open(out + ".api.json", "w"), indent=1)
    post("/free", {"unload_models": True, "free_memory": True}) if False else None
    t = time.time(); pid = post("/prompt", {"prompt": g})["prompt_id"]
    while True:
        h = json.load(urllib.request.urlopen(f"{URL}/history/{pid}"))
        if pid in h:
            st = h[pid]["status"]
            if st.get("status_str") != "success":
                msg = [m for m in st.get("messages", []) if m[0] == "execution_error"]
                sys.exit("FAILED: " + json.dumps(msg)[:2500])
            outs = h[pid]["outputs"]; break
        time.sleep(3)
    json.dump(outs, open(out + ".outputs.json", "w"), indent=1)
    f = next(iter(v for v in outs[save].values() if isinstance(v, list)))[0]
    q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""), "type": f.get("type", "output")})
    open(out, "wb").write(urllib.request.urlopen(f"{URL}/view?{q}").read())
    print(f"{mode} {out} {time.time()-t:.0f}s {os.path.getsize(out)/1e6:.1f}MB")
main()
