#!/usr/bin/env python3
"""Corrects an existing concept image with Qwen-Image-Edit 2511 via the ComfyUI HTTP API.
usage: gen_edit.py <in_image> <out_png> "<instruction>" [seed]
EDIT_MODEL=qwen21 switches to Qwen-Image 2.1 with the image as a reference (25 steps, cfg 1)."""
import json, os, sys, time, uuid, urllib.request, urllib.parse, mimetypes
URL = "http://127.0.0.1:8188"
def post(path, data):
    r = urllib.request.Request(URL + path, json.dumps(data).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r))
def upload(p):
    b = uuid.uuid4().hex; name = "edit_in_" + p.replace("/", "_")
    body = (f'--{b}\r\nContent-Disposition: form-data; name="image"; filename="{name}"\r\nContent-Type: {mimetypes.guess_type(p)[0]}\r\n\r\n').encode() + open(p, "rb").read() + \
           (f'\r\n--{b}\r\nContent-Disposition: form-data; name="overwrite"\r\n\r\ntrue\r\n--{b}--\r\n').encode()
    r = urllib.request.Request(URL + "/upload/image", body, {"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.load(urllib.request.urlopen(r))["name"]
src, out, text = sys.argv[1], sys.argv[2], sys.argv[3]; seed = int(sys.argv[4]) if len(sys.argv) > 4 else 1
g = {
  "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_edit_2511_fp8mixed.safetensors", "weight_dtype": "default"}},
  "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_2.5_vl_7b_fp8_scaled.safetensors", "type": "qwen_image"}},
  "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}},
  "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": 3.1}},
  "5": {"class_type": "CFGNorm", "inputs": {"model": ["4", 0], "strength": 1.0}},
  "6": {"class_type": "LoadImage", "inputs": {"image": upload(src)}},
  "7": {"class_type": "FluxKontextImageScale", "inputs": {"image": ["6", 0]}},
  "8": {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["2", 0], "vae": ["3", 0], "image1": ["7", 0], "prompt": text}},
  "9": {"class_type": "TextEncodeQwenImageEditPlus", "inputs": {"clip": ["2", 0], "vae": ["3", 0], "image1": ["7", 0], "prompt": ""}},
  "10": {"class_type": "VAEEncode", "inputs": {"pixels": ["7", 0], "vae": ["3", 0]}},
  "11": {"class_type": "KSampler", "inputs": {"model": ["5", 0], "positive": ["8", 0], "negative": ["9", 0], "latent_image": ["10", 0],
         "seed": seed, "steps": 20, "cfg": 4.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
  "12": {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}},
  "13": {"class_type": "SaveImage", "inputs": {"images": ["12", 0], "filename_prefix": "concept_test/edit2511"}},
}
if os.environ.get("EDIT_MODEL") == "qwen21":
    ref = g["6"]["inputs"]["image"]
    g = {
      "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_2.1_bf16.safetensors", "weight_dtype": "default"}},
      "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_bf16.safetensors", "type": "qwen_image"}},
      "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
      "4": {"class_type": "QwenImage21Cache", "inputs": {"model": ["1", 0], "device": "auto", "dtype": "default"}},
      "6": {"class_type": "LoadImage", "inputs": {"image": ref}},
      "5": {"class_type": "TextEncodeQwenImage21", "inputs": {"clip": ["2", 0], "vae": ["3", 0], "prompt": text, "negative_prompt": "", "resolution": int(os.environ.get("EDIT_RES", "1344")), "images.image_1": ["6", 0]}},
      "11": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1], "latent_image": ["5", 2],
             "seed": seed, "steps": 25, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
      "12": {"class_type": "VAEDecode", "inputs": {"samples": ["11", 0], "vae": ["3", 0]}},
      "13": {"class_type": "SaveImage", "inputs": {"images": ["12", 0], "filename_prefix": "concept_test/qwen21_edit"}},
    }
t = time.time(); pid = post("/prompt", {"prompt": g})["prompt_id"]
while True:
    h = json.load(urllib.request.urlopen(f"{URL}/history/{pid}"))
    if pid in h:
        st = h[pid]["status"]
        if st.get("status_str") == "error": sys.exit(json.dumps(st)[:2000])
        im = h[pid]["outputs"]["13"]["images"][0]
        open(out, "wb").write(urllib.request.urlopen(f"{URL}/view?" + urllib.parse.urlencode(im)).read())
        print("edit2511", out, f"{time.time()-t:.0f}s"); break
    time.sleep(2)
