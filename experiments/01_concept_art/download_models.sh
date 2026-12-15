#!/usr/bin/env bash
# Downloads the latest local image models used in the concept-art comparison into the ComfyUI models dir.
M="${MODELS_DIR:-$HOME/Projects/ai/models}"
dl(){ local repo=$1 rel=$2 out="$M/$2"; mkdir -p "$(dirname "$out")"
  if [ -f "$out" ]; then echo "have $rel"; return; fi
  curl -sSL --retry 8 --retry-delay 5 -C - -o "$out.part" "https://huggingface.co/$repo/resolve/main/$rel" && mv "$out.part" "$out" && echo "done $rel $(date +%T)"; }
dl Comfy-Org/Qwen-Image-2.1 vae/qwen_image_2.1_vae_bf16.safetensors
dl black-forest-labs/flux-3-image-klein-comfy vae/flux2-vae.safetensors
dl Comfy-Org/MiniMax-H3-Image vae/minimax_h3_image_vae_fp16.safetensors
dl black-forest-labs/flux-3-image-klein-comfy text_encoders/qwen3vl_4b_bf16.safetensors
dl black-forest-labs/flux-3-image-klein-comfy diffusion_models/flux3-image-klein-base-bf16.safetensors
dl Comfy-Org/Qwen-Image-2.1 diffusion_models/qwen_image_2.1_bf16.safetensors
dl Comfy-Org/Qwen-Image-2.1 text_encoders/qwen3vl_8b_bf16.safetensors
dl Comfy-Org/MiniMax-H3-Image diffusion_models/minimax_h3_image_pruned_int8_convrot.safetensors
dl Comfy-Org/MiniMax-H3-Image text_encoders/qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors
echo ALL_DONE
