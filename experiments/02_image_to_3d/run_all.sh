#!/usr/bin/env bash
# Runs the image-to-3D comparison matrix and renders every result. Logs to run_all.log
cd "$(dirname "$0")"; C=../01_concept_art
run(){ local name=$1; shift; [ -f out/$name.glb ] || python3 gen_3d.py "$@" out/$name.glb 42 2>&1 | cut -c1-1500; 
  [ -f out/$name.glb ] && [ ! -f renders/${name}_sheet.png ] && blender -b -P render_glb.py -- "$PWD/out/$name.glb" "$PWD/renders/$name" 2>&1 | grep -E "^STATS" | cut -c1-600; }
run trellis2_codex_p1 trellis2 $C/codex/p1_run1.png
run hunyuan21_codex_p1 hunyuan21 $C/codex/p1_run1.png
run pixal3dmv_codex_p4 pixal3d_mv views/codex_p4_front.png views/codex_p4_left.png views/codex_p4_back.png views/codex_p4_right.png
run pixal3dmv_qwen21_p4 pixal3d_mv views/qwen21_p4_front.png views/qwen21_p4_left.png views/qwen21_p4_back.png views/qwen21_p4_right.png
run pixal3d_agy_p1 pixal3d $C/agy/p1_run1.jpg
run pixal3d_qwen21_p1 pixal3d $C/local_qwen21/p1_run1.png
run pixal3d_h3_p1 pixal3d $C/local_h3_image/p1_run1.png
run pixal3d_codex_p3 pixal3d $C/codex/p3_run1.png
run trellis2_codex_p3 trellis2 $C/codex/p3_run1.png
run hunyuan21_codex_p3 hunyuan21 $C/codex/p3_run1.png
run pixal3d_qwen21_p3 pixal3d $C/local_qwen21/p3_run1.png
echo ALL_DONE
