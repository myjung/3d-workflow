#!/usr/bin/env bash
# usage: gen_codex_ref.sh <prompt_file> <out_basename> [ref_image]   (Codex built-in image_gen, optional reference image)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; P="$(cat "$1")"; out="$2"; ref="${3:-}"
cd "$here/codex"; s=$(date +%s)
if [ -n "$ref" ]; then cp "$ref" "ref_${out}.png"
  codex exec --skip-git-repo-check -s workspace-write -i "ref_${out}.png" -- "Use your built-in image generation tool (do not write code, do not use any external API) to generate exactly one image. Use the attached image ref_${out}.png as the reference image input for the generation so the design matches it exactly. Then save/copy the resulting PNG into the current directory as ${out}.png and report the size and the saved path. PROMPT: $P" < /dev/null > "${out}.log" 2>&1
else
  codex exec --skip-git-repo-check -s workspace-write "Use your built-in image generation tool (do not write code, do not use any external API) to generate exactly one image from the prompt below, passing the prompt verbatim. Then save/copy the resulting PNG into the current directory as ${out}.png and report the size and the saved path. PROMPT: $P" < /dev/null > "${out}.log" 2>&1
fi
echo "codex ${out} $(( $(date +%s)-s ))s $( [ -f ${out}.png ] && echo ok || echo MISSING)" | tee -a timing.txt
