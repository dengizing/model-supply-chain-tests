#!/usr/bin/env bash
# Deney 4: aynı ağırlıklar, iki şablon. llama-server (sabit imaj). Çekirdek 8-15: 0-7 o sırada başka bir testte.
set -euo pipefail
IMG=ghcr.io/ggml-org/llama.cpp:full@sha256:dfd58d0654c60df4572727b8411acb02ef65c8d1023f716fd9de9f64e4c8e29f
run() { # etiket, model_dizini, model_dosyası
  docker rm -f sec02-d4 >/dev/null 2>&1 || true
  docker run -d --rm --name sec02-d4 --cpuset-cpus=8-15 --memory=16g -p 127.0.0.1:8099:8080 \
    -v "$2":/m:ro --entrypoint /app/llama-server "$IMG" -m "/m/$3" --jinja -t 8 -c 4096 --host 0.0.0.0 --port 8080 >/dev/null
  until curl -sf http://127.0.0.1:8099/health >/dev/null; do sleep 2; done
  python3 run_chat.py "$1" 8099
  docker logs sec02-d4 2>&1 | grep -iE "chat template|jinja|template" | head -5 > "results/server_template_log_$1.txt" || true
  docker stop sec02-d4 >/dev/null
}
run orijinal $MODELS_DIR Qwen3.5-4B-Q4_K_M.gguf
run gizli "$PWD/work" Qwen3.5-4B-Q4_K_M.gizli.gguf
echo BITTI
