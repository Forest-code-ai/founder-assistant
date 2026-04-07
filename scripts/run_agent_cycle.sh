#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
QUEUE_ROOT="${QUEUE_ROOT:-$ROOT_DIR/runtime_memory/task_queue}"
MEMORY_ROOT="${MEMORY_ROOT:-$ROOT_DIR/runtime_memory}"
REPO_ROOT="${REPO_ROOT:-$ROOT_DIR}"
OLLAMA_MODEL="${OLLAMA_MODEL:-llama3.1}"
OLLAMA_HOST="${OLLAMA_HOST:-http://127.0.0.1:11434}"

cd "$ROOT_DIR"
python3 -m founder_assistant.agent_runner.runner \
  --queue-root "$QUEUE_ROOT" \
  --memory-root "$MEMORY_ROOT" \
  --repo-root "$REPO_ROOT" \
  --ollama-model "$OLLAMA_MODEL" \
  --ollama-host "$OLLAMA_HOST"
