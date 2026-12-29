#!/usr/bin/env bash
# 重启本机 Ollaya（先 stop_ollaya.sh，再 start_ollaya.sh）。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "============================================================"
echo "  重启 Ollaya"
echo "============================================================"

bash "$ROOT/stop_ollaya.sh"
sleep 1
bash "$ROOT/start_ollaya.sh"
