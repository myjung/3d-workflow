#!/usr/bin/env python3
"""Headless local concept-art generation via ComfyUI HTTP API.
usage: gen_local.py <qwen|zit|qwen21|h3> <prompt_file> <out_png> <WxH> [seed]"""
import json, sys, time, urllib.request, urllib.parse
URL = "http://127.0.0.1:8188"
MODELS = {
  "qwen": dict(unet="qwen_image_2512_fp8_e4m3fn.safetensors", clip="qwen_2.5_vl_7b_fp8_scaled.safetensors", clip_type="qwen_image",
               vae="qwen_image_vae.safetensors", shift=3.1, steps=50, cfg=4.0, sampler="euler", sched="simple"),
  "zit":  dict(unet="z_image_turbo_bf16.safetensors", clip="qwen_3_4b.safetensors", clip_type="lumina2",
               vae="z_image_ae.safetensors", shift=3.0, steps=9, cfg=1.0, sampler="res_multistep", sched="simple"),
}
def post(path, data):
    r = urllib.request.Request(URL + path, json.dumps(data).encode(), {"Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(r))
def main():
    m = MODELS.get(sys.argv[1], MODELS["zit"]); prompt = open(sys.argv[2]).read().strip(); out = sys.argv[3]
    w, h = map(int, sys.argv[4].split("x")); seed = int(sys.argv[5]) if len(sys.argv) > 5 else 1
    g = {
      "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["unet"], "weight_dtype": "default"}},
      "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["clip"], "type": m["clip_type"]}},
      "3": {"class_type": "VAELoader", "inputs": {"vae_name": m["vae"]}},
      "4": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": m["shift"]}},
      "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
      "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": " "}},
      "7": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
      "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["7", 0],
            "seed": seed, "steps": m["steps"], "cfg": m["cfg"], "sampler_name": m["sampler"], "scheduler": m["sched"], "denoise": 1.0}},
      "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
      "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "concept_test/" + sys.argv[1]}},
    }
    if sys.argv[1] == "qwen21":  # Qwen-Image 2.1 (official ComfyUI template graph, prompt enhancer off)
        g = {
          "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "qwen_image_2.1_bf16.safetensors", "weight_dtype": "default"}},
          "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_8b_bf16.safetensors", "type": "qwen_image"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_2.1_vae_bf16.safetensors"}},
          "4": {"class_type": "QwenImage21Cache", "inputs": {"model": ["1", 0], "device": "auto", "dtype": "default"}},
          "5": {"class_type": "TextEncodeQwenImage21", "inputs": {"clip": ["2", 0], "prompt": prompt, "negative_prompt": "", "resolution": 1024}},
          "7": {"class_type": "EmptyLatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
          "8": {"class_type": "KSampler", "inputs": {"model": ["4", 0], "positive": ["5", 0], "negative": ["5", 1], "latent_image": ["7", 0],
                "seed": seed, "steps": 25, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
          "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
          "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "concept_test/qwen21"}},
        }
    if sys.argv[1] == "h3":  # MiniMax H3-Image (official ComfyUI template graph, caption expander off, CFG-distilled 6 steps)
        g = {
          "1": {"class_type": "UNETLoader", "inputs": {"unet_name": "minimax_h3_image_pruned_int8_convrot.safetensors", "weight_dtype": "default"}},
          "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors", "type": "minimax"}},
          "3": {"class_type": "VAELoader", "inputs": {"vae_name": "minimax_h3_image_vae_fp16.safetensors"}},
          "5": {"class_type": "MiniMaxH3ImageConditioning", "inputs": {"clip": ["2", 0], "vae": ["3", 0], "prompt": prompt, "width": w, "height": h}},
          "6": {"class_type": "ConditioningZeroOut", "inputs": {"conditioning": ["5", 0]}},
          "8": {"class_type": "KSampler", "inputs": {"model": ["1", 0], "positive": ["5", 0], "negative": ["6", 0], "latent_image": ["5", 1],
                "seed": seed, "steps": 6, "cfg": 1.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0}},
          "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
          "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "concept_test/h3"}},
        }
    t = time.time(); pid = post("/prompt", {"prompt": g})["prompt_id"]
    while True:
        h_ = json.load(urllib.request.urlopen(f"{URL}/history/{pid}"))
        if pid in h_:
            st = h_[pid]["status"]
            if st.get("status_str") != "success": sys.exit(f"FAILED: {json.dumps(st)[:1500]}")
            img = h_[pid]["outputs"]["10"]["images"][0]; break
        time.sleep(2)
    q = urllib.parse.urlencode(img)
    open(out, "wb").write(urllib.request.urlopen(f"{URL}/view?{q}").read())
    print(f"{sys.argv[1]} {out} {time.time()-t:.0f}s")
main()
