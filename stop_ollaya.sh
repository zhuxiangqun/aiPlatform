#!/usr/bin/env bash
# 停止本机 Ollaya（独立裁决服务）。
# 非目标：不改 stop.sh；不碰 decision_shadow 采样开关。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
AIPLAT_HOME="${AIPLAT_HOME:-$HOME/.aiplat}"
PID_FILE="${AIPLAT_HOME}/ollaya.pid"
PY="${ROOT}/.venv/bin/python"
[[ -x "$PY" ]] || PY=python3

resolve_endpoint() {
  local ep="${AIPLAT_DECISION_SHADOW_ENDPOINT:-}"
  if [[ -z "$ep" && -f "$AIPLAT_HOME/decision_shadow.yaml" ]]; then
    ep="$(
      "$PY" - "$AIPLAT_HOME/decision_shadow.yaml" <<'PY' 2>/dev/null || true
import sys
try:
    import yaml
    data = yaml.safe_load(open(sys.argv[1], encoding="utf-8")) or {}
    print(str(data.get("endpoint") or "").strip())
except Exception:
    print("")
PY
    )"
  fi
  ep="${ep:-http://127.0.0.1:11435}"
  echo "${ep%/}"
}

ollaya_reachable() {
  local ep="$1"
  if curl -sS --connect-timeout 1 --max-time 2 "$ep/" 2>/dev/null | grep -qi 'ollaya'; then
    return 0
  fi
  curl -sS -o /dev/null -w "%{http_code}" --connect-timeout 1 --max-time 2 \
    "$ep/api/version" 2>/dev/null | grep -qE '^[23]'
}

find_ollaya_bin() {
  if [[ -n "${OLLAYA_BIN:-}" && -x "$OLLAYA_BIN" ]]; then
    echo "$OLLAYA_BIN"
    return 0
  fi
  if command -v ollaya >/dev/null 2>&1; then
    command -v ollaya
    return 0
  fi
  local app_bin="/Applications/Ollaya.app/Contents/MacOS/ollaya"
  if [[ -x "$app_bin" ]]; then
    echo "$app_bin"
    return 0
  fi
  return 1
}

kill_pidfile() {
  [[ -f "$PID_FILE" ]] || return 0
  local pid
  pid="$(tr -d '[:space:]' <"$PID_FILE" || true)"
  if [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null; then
    echo "结束 start_ollaya.sh 记录的进程 pid=$pid"
    kill "$pid" 2>/dev/null || true
    sleep 0.5
    if kill -0 "$pid" 2>/dev/null; then
      kill -9 "$pid" 2>/dev/null || true
    fi
  fi
  rm -f "$PID_FILE"
}

ENDPOINT="$(resolve_endpoint)"
echo "Ollaya endpoint: $ENDPOINT"

if ! ollaya_reachable "$ENDPOINT"; then
  echo "✓ 未在运行"
  kill_pidfile
  exit 0
fi

if BIN="$(find_ollaya_bin)"; then
  echo "使用: $BIN stop"
  # 无 MODEL 参数 → 停整个 server
  "$BIN" stop || true
else
  echo "⚠ 找不到 ollaya 可执行文件，改用 pid 文件兜底" >&2
fi

kill_pidfile

for i in $(seq 1 20); do
  if ! ollaya_reachable "$ENDPOINT"; then
    echo "✓ Ollaya 已停止: $ENDPOINT"
    exit 0
  fi
  sleep 0.3
done

echo "✗ 停止后仍可达: $ENDPOINT" >&2
echo "  → 可手动: ollaya stop  或  kill \$(lsof -t -iTCP:11435 -sTCP:LISTEN)" >&2
exit 1
