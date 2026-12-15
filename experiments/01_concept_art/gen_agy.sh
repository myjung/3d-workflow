#!/usr/bin/env bash
# usage: gen_agy.sh <prompt_file> <out_basename>   (headless image generation via Antigravity CLI; image lands in brain/<conversation_id>/)
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; P="$(cat "$1")"; out="$2"
brain="$HOME/.gemini/antigravity-cli/brain"
cd "$here/agy"
s=$(date +%s)
for attempt in 1 2 3; do
  agy --sandbox --mode accept-edits --print-timeout 600s --output-format json -p="Use your built-in image generation tool (do not write code, do not run shell commands, do not use any external API) to generate exactly one image from the prompt below, passing the prompt verbatim. Wait until the image exists, then reply with only the generated file path. PROMPT: $P" > "${out}.json" 2>"${out}.log" || true
  cid=$(grep -o '"conversation_id":"[^"]*"' "${out}.json" | head -1 | cut -d'"' -f4)
  for i in $(seq 1 30); do
    f=$(ls -t "$brain/$cid"/*.{jpg,jpeg,png,webp} 2>/dev/null | head -1 || true)
    [ -n "$f" ] && break; sleep 4
  done
  [ -n "${f:-}" ] && { cp "$f" "${out}.${f##*.}"; break; }
done
echo "agy ${out} $(( $(date +%s)-s ))s attempts=${attempt} file=${f:-NONE}" | tee -a timing.txt
