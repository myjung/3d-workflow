#!/usr/bin/env bash
# Downloads local image-to-3D models (Pixal3D, TRELLIS.2, Hunyuan3D 2.1 + helpers) for the native ComfyUI templates.
M="${MODELS_DIR:-$HOME/Projects/ai/models}"; C="${COMFY_MODELS_DIR:-$HOME/Projects/ai/ComfyUI/models}"
dl(){ local base=$1 repo=$2 rel=$3 out="$1/${4:-$3}"; mkdir -p "$(dirname "$out")"
  if [ -f "$out" ]; then echo "have $rel"; return; fi
  curl -sSL --retry 8 --retry-delay 5 -C - -o "$out.part" "https://huggingface.co/$repo/resolve/main/$rel" && mv "$out.part" "$out" && echo "done $rel $(date +%T)"; }
dl "$M" Comfy-Org/Pixal3D vae/trellis_2_shape_vae_bf16.safetensors
dl "$M" Comfy-Org/Pixal3D vae/trellis_2_texture_vae_bf16.safetensors
dl "$M" Comfy-Org/Pixal3D clip_vision/dino_v3_L_naf_fp32.safetensors
dl "$C" Comfy-Org/MoGe geometry_estimation/moge_2_vitl_normal_fp16.safetensors
dl "$C" Comfy-Org/BiRefNet background_removal/birefnet.safetensors
dl "$M" Comfy-Org/Pixal3D diffusion_models/pixal3d_bf16.safetensors
dl "$M" Comfy-Org/TRELLIS.2 diffusion_models/trellis_2_bf16.safetensors
dl "$M" Comfy-Org/Pixal3D diffusion_models/pixal3d_multiview_bf16.safetensors
dl "$M" Comfy-Org/hunyuan3D_2.1_repackaged hunyuan_3d_v2.1.safetensors checkpoints/hunyuan_3d_v2.1.safetensors
echo ALL_DONE
