#!/usr/bin/env bash
cd "$(dirname "$0")"; C=../01_concept_art
free_vram(){ curl -s -X POST localhost:8188/free -H 'Content-Type: application/json' -d '{"unload_models":true,"free_memory":true}' >/dev/null; sleep 3; }
run(){ local name=$1; shift; free_vram; [ -f out/$name.glb ] || python3 gen_3d.py "$@" out/$name.glb 42 2>&1 | cut -c1-300;
  [ -f out/$name.glb ] && [ ! -f renders/${name}_sheet.png ] && blender -b -P render_glb.py -- "$PWD/out/$name.glb" "$PWD/renders/$name" 2>&1 | grep -E "^STATS" | cut -c1-600; }
run pixal3d_codex_p1 pixal3d $C/codex/p1_run1.png
run hunyuan21_codex_p1 hunyuan21 $C/codex/p1_run1.png
run pixal3d_codex_p3 pixal3d $C/codex/p3_run1.png
run trellis2_codex_p3 trellis2 $C/codex/p3_run1.png
[ -f out/pixal3d_codex_p3.glb ] || TRELLIS_RES=1024 run pixal3d_codex_p3 pixal3d $C/codex/p3_run1.png
[ -f out/trellis2_codex_p3.glb ] || TRELLIS_RES=1024 run trellis2_codex_p3 trellis2 $C/codex/p3_run1.png
run pixal3d_qwen21_p3 pixal3d $C/local_qwen21/p3_run1.png
echo ALL_DONE
