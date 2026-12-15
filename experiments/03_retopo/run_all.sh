#!/usr/bin/env bash
# Sequential, low-priority batch over the 12 TRELLIS.2 meshes. Waits while free RAM is low.
cd "$(dirname "$0")"
IN=../02_image_to_3d/out
for f in $IN/trellis2_codex_{c1,c2,d1,d2,d3,p1,p3}.glb $IN/trellis2_qwen21_{c1,c2,d2,d3,p3b}.glb; do
  n=$(basename "$f" .glb); n=${n#trellis2_}
  [ -f "out/$n/metrics.json" ] && [ -z "$FORCE" ] && { echo "skip $n"; continue; }
  while [ "$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)" -lt 10 ]; do echo "waiting for RAM"; sleep 60; done
  echo "== $n $(date +%T) load $(cut -d' ' -f1 /proc/loadavg)"
  nice -n 19 ionice -c3 blender -b -t 4 -P run_asset.py -- "$f" "$n" 10000 > "work/$n.log" 2>&1
  grep -E "^\[retopo\] (quadwild|instantmeshes|quadriflow).*(FAILED|EXC)" "work/$n.log" | cut -c1-300
done
echo ALLDONE
