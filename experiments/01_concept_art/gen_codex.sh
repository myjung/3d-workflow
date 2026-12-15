#!/usr/bin/env bash
# usage: gen_codex.sh <prompt_file> <out_basename>   (headless image generation via Codex CLI built-in image_gen)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; P="$(cat "$1")"; out="$2"
cd "$here/codex"
s=$(date +%s)
codex exec --skip-git-repo-check -s workspace-write "Use your built-in image generation tool (do not write code, do not use any external API) to generate exactly one image from the prompt below, passing the prompt verbatim. Then save/copy the resulting PNG into the current directory as ${out}.png and report the size and the saved path. PROMPT: $P" < /dev/null > "${out}.log" 2>&1
echo "codex ${out} $(( $(date +%s)-s ))s" | tee -a timing.txt
