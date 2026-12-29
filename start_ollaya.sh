#!/usr/bin/env bash
# 启动本机 Ollaya（独立裁决：工厂 HITL L1 / 小朱答审）。
# 非目标：不改 start.sh 默认启停；不打开 decision_shadow 采样（ENABLED 仍默关）。
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
AIPLAT_HOME="${AIPLAT_HOME:-$HOME/.aiplat}"
LOG_DIR="${AIPLAT_HOME}/logs"
PID_FILE="${AIPLAT_HOME}/ollaya.pid"
LOG_FILE="${LOG_DIR}/ollaya_serve.log"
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

ENDPOINT="$(resolve_endpoint)"
echo "Ollaya endpoint: $ENDPOINT"

if ollaya_reachable "$ENDPOINT"; then
  echo "✓ 已在运行，无需重复启动"
  exit 0
fi

if ! BIN="$(find_ollaya_bin)"; then
  echo "✗ 找不到 ollaya 可执行文件" >&2
  echo "  → 安装 Ollaya.app，或把 ollaya 放进 PATH，或设 OLLAYA_BIN=/path/to/ollaya" >&2
  exit 1
fi
echo "使用: $BIN"

mkdir -p "$LOG_DIR"

# 后台 serve；日志落 AIPLAT_HOME，便于排查「服务未就绪」
nohup "$BIN" serve >>"$LOG_FILE" 2>&1 &
echo $! >"$PID_FILE"
echo "已后台启动 pid=$(cat "$PID_FILE")  log=$LOG_FILE"

# 冷启可能数秒；最多等 ~20s
for i in $(seq 1 40); do
  if ollaya_reachable "$ENDPOINT"; then
    echo "✓ Ollaya 就绪: $ENDPOINT （工厂 L1 / 小朱答审可用）"
    echo "  提示: 影子采样仍默关；配置见 $AIPLAT_HOME/decision_shadow.yaml"
    exit 0
  fi
  sleep 0.5
done

echo "✗ 启动超时仍不可达: $ENDPOINT" >&2
echo "  → 查看日志: tail -n 80 $LOG_FILE" >&2
echo "  → 也可手动: open -a Ollaya  或  $BIN serve" >&2
exit 1
