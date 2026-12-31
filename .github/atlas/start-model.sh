#!/usr/bin/env bash
# No mounts or GitHub credentials. Only the runner can connect to the model.
set -euo pipefail
image='ollama/ollama@sha256:3d8a05e3432d50ea57594fabe971e46cc8fe963a0f9f8c40400bd56cd5388e47'
docker run --detach --name fma-ai --publish 127.0.0.1:11434:11434 \
  -e OLLAMA_NUM_PARALLEL=1 -e OLLAMA_KEEP_ALIVE=15m "$image"
for i in {1..30}; do
  if curl -fsS http://127.0.0.1:11434/api/version; then break; fi
  sleep 1
done
for i in 1 2; do
  if docker exec fma-ai ollama pull qwen3:4b-instruct-2507-q4_K_M > "$RUNNER_TEMP/model.log" 2>&1; then
    docker exec fma-ai ollama list
    exit 0
  fi
  tail -c 400 "$RUNNER_TEMP/model.log"
  sleep 3
done
exit 1
