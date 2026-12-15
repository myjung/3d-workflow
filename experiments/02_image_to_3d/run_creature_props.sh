#!/usr/bin/env bash
# TRELLIS.2 on creature / everyday-prop concept art (+ drone retry renders)
cd "$(dirname "$0")"; C=../01_concept_art
free_vram(){ curl -s -X POST localhost:8188/free -H 'Content-Type: application/json' -d '{"unload_models":true,"free_memory":true}' >/dev/null; sleep 3; }
run(){ local name=$1; shift; free_vram; [ -f out/$name.glb ] || python3 gen_3d.py "$@" out/$name.glb 42 2>&1 | cut -c1-300;
  [ -f out/$name.glb ] && [ ! -f renders/${name}_sheet.png ] && blender -b -P render_glb.py -- "$PWD/out/$name.glb" "$PWD/renders/$name" 2>&1 | grep -E "^STATS" | cut -c1-600; }
run trellis2_codex_p3 trellis2 $C/codex/p3_run1.png
run trellis2_qwen21_p3b trellis2 $C/local_qwen21/p3b_seed2.png
for k in c1 c2 d1 d2 d3; do run trellis2_codex_$k trellis2 $C/codex/${k}_run1.png; done
for k in c1 c2 d2 d3; do run trellis2_qwen21_$k trellis2 $C/local_qwen21/${k}_run1.png; done
echo ALL_DONE
