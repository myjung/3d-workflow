#!/usr/bin/env bash
# Starts the local ComfyUI server headlessly for the pipeline (127.0.0.1:8188). Extra args are passed through.
cd $HOME/Projects/ai/ComfyUI
nohup .venv/bin/python main.py --listen 127.0.0.1 --port 8188 "$@" > "${COMFY_LOG:-/tmp/comfy_pipeline.log}" 2>&1 &
for i in $(seq 1 60); do curl -s -m 2 localhost:8188/system_stats >/dev/null && { echo "up"; exit 0; }; sleep 3; done; echo "failed to start"; exit 1
