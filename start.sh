#!/bin/bash

# aiPlat-platform 三层 + platform/app + 前端 启动脚本
# 启动顺序:
#   aiPlat-infra (8001) → aiPlat-core (8002) → aiPlat-platform (8003) → aiPlat-app (8004) → aiPlat-management (8000) → frontend (5173)
#   (infra MUST start first — core depends on infra for LLM model discovery and calls)

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$SCRIPT_DIR"

load_env_file () {
  local env_file="$1"
  if [ -f "$env_file" ]; then
    set -a
    # shellcheck disable=SC1090
    . "$env_file"
    set +a
  fi
}

# 项目根目录本地环境配置
load_env_file "$PROJECT_ROOT/.env"
load_env_file "$PROJECT_ROOT/.env.local"

VENV_DIR="$PROJECT_ROOT/.venv"
PY="$VENV_DIR/bin/python"
PIP="$VENV_DIR/bin/pip"
# Some Python distributions (e.g. uv-managed) mark environments as externally managed (PEP 668),
# which makes pip refuse installs unless explicitly overridden.
PIP_FLAGS="--break-system-packages"
# Reduce noisy warnings like "script is installed in ... which is not on PATH".
export PIP_NO_WARN_SCRIPT_LOCATION=1

# Ensure venv console scripts (e.g., mineru) are discoverable for subprocess() calls.
export PATH="$VENV_DIR/bin:$PATH"

# 统一数据目录（KB/执行记录等），确保 core/platform/app 使用同一份持久化路径。
# 默认放在项目目录下，避免不同用户/不同启动方式导致写到不同的 ~/.aiplat。
export AIPLAT_HOME="${AIPLAT_HOME:-$HOME/.aiplat}"
export AIPLAT_PROJECT_ROOT="${AIPLAT_PROJECT_ROOT:-$PROJECT_ROOT}"
export AIPLAT_KB_TENANTS_DIR="${AIPLAT_KB_TENANTS_DIR:-$AIPLAT_HOME/kb/tenants}"
export AIPLAT_REPO_ROOT="${AIPLAT_REPO_ROOT:-$PROJECT_ROOT}"
# file_operations 白名单：模版库/输出目录在 AIPLAT_HOME；仓库内素材可读。空值会禁用整个工具。
export AIPLAT_FILE_OPERATIONS_ALLOWED_ROOTS="${AIPLAT_FILE_OPERATIONS_ALLOWED_ROOTS:-$AIPLAT_HOME:$PROJECT_ROOT}"
mkdir -p "$AIPLAT_HOME/logs"

# Execution DB retention: keep last 7 days of syscall events, auto-prune on start
export AIPLAT_EXECUTION_DB_RETENTION_DAYS="${AIPLAT_EXECUTION_DB_RETENTION_DAYS:-7}"
export AIPLAT_EXECUTION_DB_VACUUM_ON_PRUNE="${AIPLAT_EXECUTION_DB_VACUUM_ON_PRUNE:-true}"

# Self-learning: enable evolution engine + A/B prompt optimization
export AIPLAT_RECORD_LEARNING_ARTIFACTS="${AIPLAT_RECORD_LEARNING_ARTIFACTS:-true}"

# ── Capability contract injection for aiPlat's own AI Agents (opencode parity) ──
# 'always' = inject ALL 24 capability contracts on every sys_llm_generate call.
#   Each contract lists the authoritative entry point + forbidden direct imports.
#   This is equivalent to what opencode sees from CAPABILITY.md (capability index).
# 'keyword' = inject only when message keywords match a capability domain.
export AIPLAT_CAPABILITY_INJECT_MODE="${AIPLAT_CAPABILITY_INJECT_MODE:-always}"

# Governance + coding-contract injection for code-generation tasks.
# 'all' = inject coding-contract (6 architecture guard rules + layer boundaries)
#   on every LLM call. ~500 tokens overhead.
# 'coding' = inject only when code_generation/code_review/refactor skills are active.
export AIPLAT_GOVERNANCE_INJECT_MODE="${AIPLAT_GOVERNANCE_INJECT_MODE:-all}"
# Governance cron: 0 = skip warmup at startup (start 5x faster). Set to 24 for hourly cron.
export AIPLAT_GOVERNANCE_CRON_HOURS="${AIPLAT_GOVERNANCE_CRON_HOURS:-0}"
# Docs sync: false = skip knowledge base sync at startup (avoids LLM calls blocking server).
# Set to true only if you need auto-sync of docs/ to Wiki on every startup.
export AIPLAT_DOCS_AUTO_SYNC="${AIPLAT_DOCS_AUTO_SYNC:-false}"
# Pipeline execution: true = delegate pipeline to Core server (8002) via HTTP API.
# Runs pipeline in Core's event loop where all LLM infrastructure is initialized.
export AIPLAT_USE_CORE_ENGINE="${AIPLAT_USE_CORE_ENGINE:-true}"

# LLM 配置 — 由 infra ModelManager 统一管理。
# 模型选择策略编辑: aiPlat-infra/config/infra/llm_profile.yaml
# API key 统一存储在 SQLite adapters 表，通过 Management UI 管理。
# 无需环境变量 — 所有模型凭据从 ~/.aiplat/aiplat_executions.sqlite3 读取。
export AIPLAT_LLM_CONFIG_PATH="${AIPLAT_LLM_CONFIG_PATH:-$PROJECT_ROOT/aiPlat-infra/config/infra/llm_profile.yaml}"
# Builder Pipeline: 单次流水线 token 预算（六阶段工厂常超 100k；默认/地板 500k）
# 为什么：shell 里若已 export 100000，`${VAR:-500000}` 不会抬升，测真阶段会显示 217k/100k
_AIPLAT_BUILDER_MAX_TOKENS_RAW="${AIPLAT_BUILDER_MAX_TOKENS:-500000}"
if ! [[ "${_AIPLAT_BUILDER_MAX_TOKENS_RAW}" =~ ^[0-9]+$ ]] || [ "${_AIPLAT_BUILDER_MAX_TOKENS_RAW}" -lt 500000 ]; then
  echo "  ⚠ AIPLAT_BUILDER_MAX_TOKENS=${_AIPLAT_BUILDER_MAX_TOKENS_RAW} < 500000 → 抬到 500000"
  export AIPLAT_BUILDER_MAX_TOKENS=500000
else
  export AIPLAT_BUILDER_MAX_TOKENS="${_AIPLAT_BUILDER_MAX_TOKENS_RAW}"
fi
unset _AIPLAT_BUILDER_MAX_TOKENS_RAW
export AIPLAT_SKILL_STRICT_VALIDATION="${AIPLAT_SKILL_STRICT_VALIDATION:-false}"  # allow legacy skills with effects/idempotent mismatch

# Reduce native BLAS thread contention/crashes (notably with libpaddle on macOS)
export OMP_NUM_THREADS="${OMP_NUM_THREADS:-1}"
export OPENBLAS_NUM_THREADS="${OPENBLAS_NUM_THREADS:-1}"
export VECLIB_MAXIMUM_THREADS="${VECLIB_MAXIMUM_THREADS:-1}"
export MKL_NUM_THREADS="${MKL_NUM_THREADS:-1}"

# Dev: disable approval gates (avoid manual approve/replay loops during local MVP).
export AIPLAT_APPROVALS_DISABLED="${AIPLAT_APPROVALS_DISABLED:-1}"
# Auto-evaluation: score every agent execution for the evaluation dashboard
export AIPLAT_ENABLE_AUTO_EVAL="${AIPLAT_ENABLE_AUTO_EVAL:-true}"
export AIPLAT_ENABLE_ORCHESTRATOR="${AIPLAT_ENABLE_ORCHESTRATOR:-true}"
export AIPLAT_SEMANTIC_CACHE_ENABLED="${AIPLAT_SEMANTIC_CACHE_ENABLED:-true}"
export AIPLAT_WIKI_INFERENCE_ENABLED="${AIPLAT_WIKI_INFERENCE_ENABLED:-true}"
export AIPLAT_EXECUTION_AUDIT="${AIPLAT_EXECUTION_AUDIT:-true}"
export PYTHONUNBUFFERED=1

# Model loading: force offline mode so sentence-transformers / transformers don't
# attempt to reach huggingface.co on startup (model files are already cached locally).
export HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-1}"
export TRANSFORMERS_OFFLINE="${TRANSFORMERS_OFFLINE:-1}"
export HF_DATASETS_OFFLINE="${HF_DATASETS_OFFLINE:-1}"

# Infra: port→service mapping for network manager (was hardcoded, now env-driven).
# Format: "port=service:name,port=service:name,..."
# macOS: prevent ObjC runtime from crashing on fork() in gunicorn workers
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES

export AIPLAT_PORT_SERVICES="${AIPLAT_PORT_SERVICES:-8002=core-api:aiPlat-core,8001=infra-api:aiPlat-infra,8000=management-api:aiPlat-management,8003=platform-api:aiPlat-platform,8004=app-api:aiPlat-app,5173=frontend-dev:frontend}"
# Infra: target processes for service manager monitoring.
# Format: "name:cmdline:port,name:cmdline:port,..."
export AIPLAT_TARGET_PROCESSES="${AIPLAT_TARGET_PROCESSES:-aiPlat-infra:gunicorn:8001,aiPlat-core:gunicorn:8002,aiPlat-platform:gunicorn:8003,aiPlat-app:gunicorn:8004,aiPlat-management:gunicorn:8000,frontend:proxy_server.py:5173}"

# Parser selection for KB ingest: auto|mineru|ocr
export AIPLAT_KB_PARSER="${AIPLAT_KB_PARSER:-auto}"

# MinerU tuning (defaults favor local CPU stability)
export AIPLAT_MINERU_BACKEND="${AIPLAT_MINERU_BACKEND:-pipeline}"
export AIPLAT_MINERU_LANG="${AIPLAT_MINERU_LANG:-ch}"
# First run may download models; allow longer timeout by default.
export AIPLAT_MINERU_TIMEOUT_SECONDS="${AIPLAT_MINERU_TIMEOUT_SECONDS:-1800}"
export AIPLAT_VIDEO_TRANSCRIBE_LANG="${AIPLAT_VIDEO_TRANSCRIBE_LANG:-auto}"
export AIPLAT_VIDEO_OCR_LANG="${AIPLAT_VIDEO_OCR_LANG:-eng+chi_sim}"

# Browser automation (browser_automation / e2e_test agents)
# 设置为 false 可看到浏览器窗口操作过程，true 则后台无头运行
export BROWSER_USE_HEADLESS="${BROWSER_USE_HEADLESS:-false}"

# Tesseract language data path (macOS Homebrew defaults). Needed for chi_sim OCR.
if [ -z "${TESSDATA_PREFIX:-}" ]; then
  if [ -d "/opt/homebrew/share/tessdata" ]; then
    export TESSDATA_PREFIX="/opt/homebrew/share/tessdata"
  elif [ -d "/usr/local/share/tessdata" ]; then
    export TESSDATA_PREFIX="/usr/local/share/tessdata"
  fi
fi

ensure_venv () {
  # Recreate venv if python is missing/broken (common after moving project folders).
  if [ ! -x "$PY" ] || ! "$PY" -V >/dev/null 2>&1; then
    echo "未发现或无法执行 $PY，正在创建虚拟环境: $VENV_DIR"
    rm -rf "$VENV_DIR" 2>/dev/null || true
    pick_py () {
      # 1) user override (absolute path recommended)
      if [ -n "${AIPLAT_PYTHON:-}" ] && [ -x "${AIPLAT_PYTHON}" ]; then
        echo "${AIPLAT_PYTHON}"
        return 0
      fi
      # 2) prefer Python >= 3.10 in PATH
      for c in python3.12 python3.11 python3.10 python3; do
        if command -v "$c" >/dev/null 2>&1; then
          echo "$(command -v "$c")"
          return 0
        fi
      done
      # 3) fallback system python
      if [ -x "/usr/bin/python3" ]; then
        echo "/usr/bin/python3"
        return 0
      fi
      return 1
    }

    PY_BOOTSTRAP="$(pick_py || true)"
    if [ -z "$PY_BOOTSTRAP" ]; then
      echo "错误：找不到 python3，请先安装 Python >= 3.10"
      exit 1
    fi

    # Ensure version >= 3.10
    PY_VER="$("$PY_BOOTSTRAP" -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null || echo "")"
    if [ -z "$PY_VER" ]; then
      echo "错误：无法获取 Python 版本：$PY_BOOTSTRAP"
      exit 1
    fi
    PY_MAJOR="${PY_VER%%.*}"
    PY_MINOR="${PY_VER##*.}"
    if [ "$PY_MAJOR" -lt 3 ] || { [ "$PY_MAJOR" -eq 3 ] && [ "$PY_MINOR" -lt 10 ]; }; then
      echo "错误：当前可用 Python 版本为 $PY_VER（$PY_BOOTSTRAP），但 aiplat-core 需要 Python >= 3.10"
      echo ""
      echo "解决方案（推荐其一）："
      echo "  1) Homebrew 安装 Python 3.11："
      echo "     brew install python@3.11"
      echo "     export AIPLAT_PYTHON=\"$(command -v python3.11 2>/dev/null || echo /opt/homebrew/bin/python3.11)\""
      echo "  2) 或者 pyenv 安装 3.11+ 后再运行本脚本"
      exit 1
    fi

    echo "使用 Python $PY_VER 创建 venv: $PY_BOOTSTRAP"
    "$PY_BOOTSTRAP" -m venv "$VENV_DIR"
  fi
  # Ensure pip exists in venv (some envs may be created without pip or pip may be broken/missing).
  if [ ! -x "$PIP" ]; then
    "$PY" -m ensurepip --upgrade >/dev/null 2>&1 || true
  fi
  "$PY" -m pip -q install --upgrade pip $PIP_FLAGS --no-warn-script-location >/dev/null 2>&1 || true
}

ensure_deps () {
  # Avoid reinstall every time; create a marker file once finished.
  if [ -f "$VENV_DIR/.aiplat_bootstrapped" ] && [ "${AIPLAT_FORCE_PIP_INSTALL:-0}" != "1" ]; then
    return 0
  fi
  echo "正在安装/更新依赖（可设置 AIPLAT_FORCE_PIP_INSTALL=1 强制重装）..."
  # NOTE: do not silence output; missing deps should be visible in terminal/logs.
  # infra MUST be installed before core — aiplat-core declares dependency on aiplat-infra
  # (local editable package; not on PyPI). Wrong order → "No matching distribution found for aiplat-infra".
  "$PY" -m pip install $PIP_FLAGS --no-warn-script-location -e "$PROJECT_ROOT/aiPlat-infra"
  "$PY" -m pip install $PIP_FLAGS --no-warn-script-location -e "$PROJECT_ROOT/aiPlat-core"
  # aiPlat-platform / aiPlat-app currently run via PYTHONPATH (no packaging metadata)
  "$PY" -m pip install $PIP_FLAGS --no-warn-script-location -e "$PROJECT_ROOT/aiPlat-management[dev]"
  # Process manager used by all layer start commands (gunicorn -c gunicorn.conf.py ...)
  "$PY" -m pip install $PIP_FLAGS --no-warn-script-location gunicorn
  # platform upload endpoints require multipart parsing
  "$PY" -m pip install $PIP_FLAGS --no-warn-script-location python-multipart
  # Browser test case generator/executor (Excel I/O)
  "$PY" -m pip install $PIP_FLAGS --no-warn-script-location openpyxl
  # OCR runtime deps (used by aiPlat-platform/kb/poc/ocr.py when engine=tesseract)
  "$PY" -m pip install $PIP_FLAGS --no-warn-script-location pillow pytesseract
  # PDF rendering dep for OCR pipeline
  "$PY" -m pip install $PIP_FLAGS --no-warn-script-location pymupdf
  # Optional: MinerU parser (structure-driven). Enable by default for better table extraction.
  # Set AIPLAT_ENABLE_MINERU=0 to skip.
  if [ "${AIPLAT_ENABLE_MINERU:-1}" = "1" ]; then
    "$PY" -m pip install $PIP_FLAGS --no-warn-script-location "mineru[core]"
  fi
  touch "$VENV_DIR/.aiplat_bootstrapped"
}

ensure_video_deps () {
  if [ "${AIPLAT_ENABLE_VIDEO_INGEST:-1}" != "1" ]; then
    return 0
  fi
  echo "检查视频解析依赖..."
  HAS_FASTER_WHISPER=$("$PY" - <<'PY'
import importlib.util
print("1" if importlib.util.find_spec("faster_whisper") else "0")
PY
)
  HAS_OPENAI_WHISPER=$("$PY" - <<'PY'
import importlib.util
print("1" if importlib.util.find_spec("whisper") else "0")
PY
)
  if [ "$HAS_FASTER_WHISPER" != "1" ] && [ "$HAS_OPENAI_WHISPER" != "1" ]; then
    echo "安装视频转写依赖: faster-whisper"
    "$PY" -m pip install $PIP_FLAGS --no-warn-script-location faster-whisper
  fi

  if [ "${AIPLAT_ENABLE_VIDEO_URL_PAGES:-1}" = "1" ]; then
    if ! "$PY" -m yt_dlp --version >/dev/null 2>&1; then
      echo "安装视频平台页面下载依赖: yt-dlp"
      "$PY" -m pip install $PIP_FLAGS --no-warn-script-location yt-dlp
    fi
  fi
}

verify_import () {
  local service="$1"
  local code="$2"
  echo "  验证 $service 模块导入..."
  # PYTHONPATH includes the project for multi-repo layout
  local errfile="/tmp/aiplat-import-verify-$$.log"
  if PYTHONPATH="$PROJECT_ROOT/aiPlat-core:$PROJECT_ROOT/aiPlat-infra:$PROJECT_ROOT/aiPlat-platform:$PROJECT_ROOT/aiPlat-app:$PROJECT_ROOT/aiPlat-management" \
     "$PY" -c "$code" >/dev/null 2>"$errfile"; then
    echo "  ✓ $service 模块导入验证通过"
    return 0
  else
    echo "  ❌ $service 模块导入失败 — 可能存在缺失的依赖模块"
    if [ -s "$errfile" ]; then
      echo "     错误详情: $(head -1 "$errfile")"
    fi
    echo "     运行 python scripts/verify_imports.py 诊断"
    rm -f "$errfile"
    return 1
  fi
}

kill_port_if_any () {
  port="$1"
  # Kill LISTEN holders first (gunicorn master/worker); then any leftover fd on port.
  local pids
  pids=$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)
  if [ -z "$pids" ]; then
    pids=$(lsof -ti :"$port" 2>/dev/null | grep -v "^$(pgrep -x 'clash-meta' 2>/dev/null || echo '99999')$" || true)
  fi
  if [ -n "$pids" ]; then
    echo "端口 $port 清理残留进程: $pids"
    for pid in $pids; do
      kill -9 "$pid" 2>/dev/null || true
    done
    local i
    for i in 1 2 3 4 5 6 7 8 9 10; do
      if ! lsof -tiTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
        break
      fi
      sleep 0.3
    done
    if lsof -tiTCP:"$port" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "⚠ 端口 $port 仍被占用，启动可能失败。请先: ./stop.sh 或 lsof -nP -iTCP:$port -sTCP:LISTEN"
    fi
  fi
}

ensure_venv
ensure_deps
ensure_video_deps

# Ensure runtime data directories exist
mkdir -p "$AIPLAT_HOME/tools"   # Plugin tool discovery (P2-12)
mkdir -p "$AIPLAT_HOME/skills"  # Workspace skills
mkdir -p "$AIPLAT_HOME/agents"  # AGENT.md role definitions
mkdir -p "$AIPLAT_HOME/output"  # Pipeline deploy output
mkdir -p "$AIPLAT_HOME/artifacts"     # ArtifactRegistry 版本化制品
mkdir -p "$AIPLAT_HOME/task_skills"   # L3 TaskSkill 记忆持久化
mkdir -p "$AIPLAT_HOME/auto_pipelines" # 自动审批流水线配置
mkdir -p "$AIPLAT_HOME/hooks"         # 用户空间 Hook 脚本
mkdir -p "$AIPLAT_HOME/ontologies"   # 多域本体 YAML 文件
# Execution DB: ~/.aiplat/aiplat_executions.sqlite3 may be a symlink into the repo;
# ensure the target directory exists so gunicorn lifespan can open it.
mkdir -p "$PROJECT_ROOT/aiPlat-core/core/data"
# If symlink target is missing, create an empty sqlite so core can boot.
_EXEC_DB_LINK="$AIPLAT_HOME/aiplat_executions.sqlite3"
_EXEC_DB_TARGET="$PROJECT_ROOT/aiPlat-core/core/data/aiplat_executions.sqlite3"
if [ -L "$_EXEC_DB_LINK" ] && [ ! -e "$_EXEC_DB_LINK" ]; then
  "$PY" -c "import sqlite3; c=sqlite3.connect(r'$_EXEC_DB_TARGET'); c.execute('PRAGMA journal_mode=WAL'); c.close()" 2>/dev/null || true
elif [ ! -e "$_EXEC_DB_LINK" ] && [ ! -e "$_EXEC_DB_TARGET" ]; then
  "$PY" -c "import sqlite3; c=sqlite3.connect(r'$_EXEC_DB_TARGET'); c.execute('PRAGMA journal_mode=WAL'); c.close()" 2>/dev/null || true
  ln -sfn "$_EXEC_DB_TARGET" "$_EXEC_DB_LINK" 2>/dev/null || true
fi

echo "============================================================"
echo "  aiPlat-platform - 启动服务"
echo "============================================================"
echo ""
echo "Python: $($PY --version 2>&1)"
echo "Python Path: $PY"
echo ""

# ===== Step 0: MinerU API (optional) =====
if [ "${AIPLAT_ENABLE_MINERU_API:-0}" = "1" ]; then
  echo "============================================================"
  echo "  Step 0/6: 启动 mineru-api (端口 8010)"
  echo "============================================================"
  kill_port_if_any 8010
  nohup "$VENV_DIR/bin/mineru-api" --host 127.0.0.1 --port 8010 > "$AIPLAT_HOME/logs/mineru-api.log" 2>&1 &
  MINERU_API_PID=$!
  echo "PID: $MINERU_API_PID"
  # Make core reuse this mineru-api by default in this mode.
  export AIPLAT_MINERU_API_URL="${AIPLAT_MINERU_API_URL:-http://127.0.0.1:8010}"
  sleep 2
  for i in 1 2 3 4 5; do
      curl -s http://127.0.0.1:8010/health >/dev/null 2>&1 && echo "✓ mineru-api 启动成功 (8010)" && break
      echo "等待... ($i/5)"
      sleep 1
  done
  echo ""
fi

# ===== Step 0: Cleanup execution DB (best-effort, before servers start) =====
_EXEC_DB="$PROJECT_ROOT/aiPlat-core/core/data/aiplat_executions.sqlite3"
if [ -f "$_EXEC_DB" ]; then
  _EVENT_COUNT=$(sqlite3 "$_EXEC_DB" "SELECT COUNT(*) FROM syscall_events;" 2>/dev/null || echo "0")
  if [ "$_EVENT_COUNT" -gt 1000000 ] 2>/dev/null; then
    echo "执行库事件数: ${_EVENT_COUNT}，清理异常运行..."
    # Speed up deletions
    sqlite3 -cmd "PRAGMA journal_mode=OFF; PRAGMA synchronous=OFF;" "$_EXEC_DB" "BEGIN TRANSACTION; DELETE FROM syscall_events WHERE run_id IS NOT NULL AND run_id IN (SELECT run_id FROM syscall_events WHERE run_id IS NOT NULL GROUP BY run_id HAVING COUNT(*) > 100000); COMMIT;" 2>/dev/null && echo "  ✓ 清理异常运行" || true
    _after=$(sqlite3 "$_EXEC_DB" "SELECT COUNT(*) FROM syscall_events;" 2>/dev/null || echo "0")
    _deleted=$((_EVENT_COUNT - _after))
    if [ "$_deleted" -gt 100000 ] 2>/dev/null; then
      echo "  ✓ 清理完成: ${_EVENT_COUNT} → ${_after} (删除 ${_deleted} 条)"
      _before_mb=$(du -m "$_EXEC_DB" 2>/dev/null | awk '{print $1}' || echo "?")
      echo "  正在回收磁盘空间 (VACUUM)..."
      sqlite3 "$_EXEC_DB" "VACUUM;" 2>/dev/null && echo "  ✓ VACUUM 完成" || echo "  ⚠ VACUUM 超时，下次启动继续"
      _after_mb=$(du -m "$_EXEC_DB" 2>/dev/null | awk '{print $1}' || echo "?")
      echo "  磁盘: ${_before_mb}MB → ${_after_mb}MB"
    else
      echo "  ✓ 清理完成: ${_EVENT_COUNT} → ${_after} (无需压缩)"
    fi
  fi
fi


# ===== Step 1: aiPlat-infra =====
echo "============================================================"
echo "  Step 1/6: 启动 aiPlat-infra (端口 8001)"
echo "============================================================"

kill_port_if_any 8001
verify_import "infra" "from infra.management.api.main import create_app"

cd "$PROJECT_ROOT/aiPlat-infra"
PYTHONPATH="$PROJECT_ROOT/aiPlat-infra" nohup "$PY" -m gunicorn -c gunicorn.conf.py -w 1 --threads 4 infra.management.api.main:create_app > "$AIPLAT_HOME/logs/infra.log" 2>&1 &
INFRA_PID=$!
echo "PID: $INFRA_PID"

sleep 3
for i in 1 2 3 4 5; do
    curl -s http://localhost:8001/api/infra/health >/dev/null 2>&1 && echo "✓ aiPlat-infra 启动成功 (8001)" && break
    echo "等待... ($i/5)"
    sleep 1
done

# ===== Ollaya 独立裁决探测（软警告；不启动、不打开影子采样）=====
# 小朱答审 / 工厂 HITL L1 经 independent_decide → POST /api/decide。
# 配置以 ~/.aiplat/decision_shadow.yaml 的 endpoint 为准；此处只探测可达性。
echo ""
echo "============================================================"
echo "  Ollaya 独立裁决探测（软检查）"
echo "============================================================"
OLLAYA_ENDPOINT="${AIPLAT_DECISION_SHADOW_ENDPOINT:-}"
if [ -z "$OLLAYA_ENDPOINT" ] && [ -f "$AIPLAT_HOME/decision_shadow.yaml" ]; then
  OLLAYA_ENDPOINT="$(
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
OLLAYA_ENDPOINT="${OLLAYA_ENDPOINT:-http://127.0.0.1:11435}"
OLLAYA_ENDPOINT="${OLLAYA_ENDPOINT%/}"
OLLAYA_OK=0
if curl -sS --connect-timeout 1 --max-time 2 "$OLLAYA_ENDPOINT/" 2>/dev/null | grep -qi 'ollaya'; then
  OLLAYA_OK=1
  echo "✓ Ollaya 可达: $OLLAYA_ENDPOINT （小朱答审 / 工厂 L1 可用）"
elif curl -sS -o /dev/null -w "%{http_code}" --connect-timeout 1 --max-time 2 \
  "$OLLAYA_ENDPOINT/api/version" 2>/dev/null | grep -qE '^[23]'; then
  OLLAYA_OK=1
  echo "✓ Ollaya 可达: $OLLAYA_ENDPOINT （小朱答审 / 工厂 L1 可用）"
else
  echo "⚠ Ollaya 未就绪: $OLLAYA_ENDPOINT"
  echo "  → 小朱独立裁决 / 工厂 HITL L1 将 unavailable（不会偷换 LLM；默认 JUDGE=ollaya）"
  echo "  → 请先打开 Ollaya.app 或执行: ollaya serve"
  echo "  → 行为配置: $AIPLAT_HOME/decision_shadow.yaml （勿设 AIPLAT_DECISION_SHADOW_ENABLED=1 当默认）"
fi
# 不 export ENABLED=1：影子采样仍默关；独立裁决只看 endpoint

# ===== Step 2: aiPlat-core =====
echo ""
echo "============================================================"
echo "  Step 2/6: 启动 aiPlat-core (端口 8002)"
echo "============================================================"

# Clean stale Python bytecode to ensure latest code is loaded
find "$PROJECT_ROOT/aiPlat-core" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

kill_port_if_any 8002
# Extra: ensure no stale gunicorn worker still holds 8002 after soft kill
pkill -f "gunicorn.*server:app" 2>/dev/null || true
sleep 0.5
kill_port_if_any 8002
verify_import "core" "import server"

export AIPLAT_EMBED_BACKEND="${AIPLAT_EMBED_BACKEND:-hash}"
export AIPLAT_EMBEDDING_BACKEND="${AIPLAT_EMBEDDING_BACKEND:-hash}"
export HF_HUB_OFFLINE="${HF_HUB_OFFLINE:-1}"

cd "$PROJECT_ROOT/aiPlat-core"
# platform on PYTHONPATH so optional `import apps.fde` registration works
PYTHONPATH="$PROJECT_ROOT/aiPlat-core:$PROJECT_ROOT/aiPlat-platform:$PROJECT_ROOT/aiPlat-infra" \
  nohup "$PY" -m gunicorn -c gunicorn.conf.py -w 1 --threads 4 server:app > "$AIPLAT_HOME/logs/core.log" 2>&1 &
CORE_PID=$!
echo "PID: $CORE_PID"
echo "  (改代码后请用 ./restart.sh 或 ./stop.sh && ./start.sh；勿只杀端口再手工起残缺进程)"

sleep 3
# 1 次 /api/core/health 返回 200 即就绪
ready=0
for i in $(seq 1 30); do
    code=$(curl -s -o /dev/null -w "%{http_code}" --max-time 8 http://localhost:8002/api/core/health 2>/dev/null || echo "000")
    if [ "$code" = "200" ]; then
        ready=1
        echo "✓ aiPlat-core 启动成功 (8002)"
        break
    fi
    echo "等待... ($i/30)"
    sleep 2
done
if [ $ready -lt 1 ]; then
    echo "⚠ aiPlat-core 健康检查超时 (可能仍需数秒完成初始化)"
fi

# ===== Step 2b: Evaluation local proxy (:8010 + worker) — local-first =====
# Default ON so Eval Center job plane works on this machine without a second host.
# Opt-out: AIPLAT_EVAL_LOCAL_PROXY=0. Conflicts with mineru on :8010 → set AIPLAT_EVAL_PORT=8011.
echo ""
echo "============================================================"
echo "  Step 2b/6: Evaluation local proxy (optional package plane)"
echo "============================================================"
export AIPLAT_EVAL_LOCAL_PROXY="${AIPLAT_EVAL_LOCAL_PROXY:-1}"
if [ "$AIPLAT_EVAL_LOCAL_PROXY" = "1" ]; then
  if [ "${AIPLAT_ENABLE_MINERU_API:-0}" = "1" ] && [ "${AIPLAT_EVAL_PORT:-8010}" = "8010" ]; then
    export AIPLAT_EVAL_PORT=8011
    echo "⊙ mineru on 8010 → eval uses AIPLAT_EVAL_PORT=8011"
  fi
  export AIPLAT_EVAL_PID_DIR="${AIPLAT_HOME}/logs"
  # Prefer workspace venv (PyJWT/uvicorn); local_proxy_up also resolves this itself.
  export AIPLAT_EVAL_PYTHON="${AIPLAT_EVAL_PYTHON:-$PY}"
  # Skill/cli_probe need docker; if Docker Desktop is up, prefer it over local_stub.
  # Opt-out: AIPLAT_EVAL_SANDBOX_BACKEND=local_stub (or off). Force: =docker.
  if [ -z "${AIPLAT_EVAL_SANDBOX_BACKEND:-}" ]; then
    if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
      export AIPLAT_EVAL_SANDBOX_BACKEND=docker
      echo "⊙ Docker ready → AIPLAT_EVAL_SANDBOX_BACKEND=docker (Skill fixture admit)"
    else
      export AIPLAT_EVAL_SANDBOX_BACKEND=local_stub
      echo "⊙ No Docker → AIPLAT_EVAL_SANDBOX_BACKEND=local_stub (Skill stays sandbox_required)"
    fi
  fi
  if bash "$PROJECT_ROOT/packages/aiplat-evaluation/scripts/local_proxy_up.sh"; then
    export AIPLAT_EVAL_SERVICE_URL="${AIPLAT_EVAL_SERVICE_URL:-http://127.0.0.1:${AIPLAT_EVAL_PORT:-8010}}"
    echo "✓ Eval local proxy → AIPLAT_EVAL_SERVICE_URL=$AIPLAT_EVAL_SERVICE_URL (sandbox=$AIPLAT_EVAL_SANDBOX_BACKEND)"
  else
    echo "⚠ Eval local proxy failed — platform stays cohost (no job plane)"
    echo "  hint: $PY -c 'import jwt,uvicorn'  # need PyJWT+uvicorn in .venv"
    echo "  log:  $AIPLAT_EVAL_PID_DIR/eval-api.log"
    tail -20 "$AIPLAT_EVAL_PID_DIR/eval-api.log" 2>/dev/null || true
    unset AIPLAT_EVAL_SERVICE_URL || true
  fi
else
  echo "⊙ Eval local proxy skipped (AIPLAT_EVAL_LOCAL_PROXY=$AIPLAT_EVAL_LOCAL_PROXY)"
fi

# ===== Step 3: aiPlat-platform =====
echo ""
echo "============================================================"
echo "  Step 3/6: 启动 aiPlat-platform (端口 8003)"
echo "============================================================"

# Clean stale Python bytecode to ensure latest code is loaded
find "$PROJECT_ROOT/aiPlat-platform" -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

kill_port_if_any 8003
verify_import "platform" "from core.api.core_facade import create_infra_database_client"

cd "$PROJECT_ROOT/aiPlat-platform"
export AIPLAT_PLATFORM_DB_PATH="${AIPLAT_PLATFORM_DB_PATH:-$PROJECT_ROOT/aiPlat-platform/data/aiplat_platform.sqlite3}"
mkdir -p "$(dirname "$AIPLAT_PLATFORM_DB_PATH")"
echo "Platform DB: $AIPLAT_PLATFORM_DB_PATH"
# DEV: allow management UI to use any apl_* api key without provisioning (MVP convenience).
export AIPLAT_PLATFORM_DEV_ALLOW_ANY_API_KEY="${AIPLAT_PLATFORM_DEV_ALLOW_ANY_API_KEY:-1}"
# DEV: grant anonymous users kb:read/kb:write scopes for local development.
export AIPLAT_PLATFORM_DEV_MODE="${AIPLAT_PLATFORM_DEV_MODE:-true}"
# Eval Center job plane (set in Step 2b when local proxy up)
if [ -n "${AIPLAT_EVAL_SERVICE_URL:-}" ]; then
  echo "Eval proxy: $AIPLAT_EVAL_SERVICE_URL"
fi
# OIDC / SSO: enterprise identity provider integration (Keycloak/Azure AD/Okta)
export AIPLAT_OIDC_ENABLED="${AIPLAT_OIDC_ENABLED:-false}"
# export AIPLAT_OIDC_DISCOVERY_URL=https://keycloak.example.com/realms/myorg
# export AIPLAT_OIDC_CLIENT_ID=aiplat
# export AIPLAT_OIDC_CLIENT_SECRET=xxx
# KB: enable semantic embedding (sentence-transformers) instead of hash-based non-semantic vectors
export AIPLAT_EMBED_BACKEND="${AIPLAT_EMBED_BACKEND:-hash}"
export AIPLAT_KB_TENANTS_DIR="${AIPLAT_KB_TENANTS_DIR:-$AIPLAT_HOME/kb/tenants}"
# KB optional features: set to enable advanced capabilities
# export AIPLAT_KB_VISION_ENABLED=true        # Vision LLM image description
# export AIPLAT_VECTOR_DB=chroma              # Chroma vector DB backend (or milvus)
# HuggingFace mirror for model downloads (China access)
export HF_ENDPOINT="${HF_ENDPOINT:-https://hf-mirror.com}"

export AIPLAT_VIDEO_WHISPER_MODEL="${AIPLAT_VIDEO_WHISPER_MODEL:-small}"
# export AIPLAT_OBJ_STORE_ENDPOINT=localhost:9000  # MinIO object storage
# export AIPLAT_QUEUE_BACKEND=redis           # Redis message queue (default: thread)
# export AIPLAT_REDIS_URL=redis://localhost:6379/0
# export AIPLAT_CHROMA_PATH=~/.aiplat/data/chroma  # Chroma persistence path
PYTHONPATH="$PROJECT_ROOT/aiPlat-platform:$PROJECT_ROOT/aiPlat-core:$PROJECT_ROOT/aiPlat-infra" nohup "$PY" -m gunicorn -c gunicorn.conf.py -w 1 --threads 4 api.rest.routes:app > "$AIPLAT_HOME/logs/platform.log" 2>&1 &
PLATFORM_PID=$!
echo "PID: $PLATFORM_PID"

sleep 3
for i in 1 2 3 4 5; do
    curl -s http://localhost:8003/health >/dev/null 2>&1 && echo "✓ aiPlat-platform 启动成功 (8003)" && break
    echo "等待... ($i/5)"
    sleep 1
done

# ===== Step 4: aiPlat-app =====
echo ""
echo "============================================================"
echo "  Step 4/6: 启动 aiPlat-app (端口 8004)"
echo "============================================================"

kill_port_if_any 8004
verify_import "app" "import api.rest.routes"

cd "$PROJECT_ROOT/aiPlat-app"
export AIPLAT_APP_DB_PATH="${AIPLAT_APP_DB_PATH:-$PROJECT_ROOT/aiPlat-app/data/aiplat_app.sqlite3}"
mkdir -p "$(dirname "$AIPLAT_APP_DB_PATH")"
echo "App DB: $AIPLAT_APP_DB_PATH"
PYTHONPATH="$PROJECT_ROOT/aiPlat-app" nohup "$PY" -m gunicorn -c gunicorn.conf.py -w 1 --threads 4 api.rest.routes:app > "$AIPLAT_HOME/logs/app.log" 2>&1 &
APP_PID=$!
echo "PID: $APP_PID"

sleep 3
for i in 1 2 3 4 5; do
    curl -s http://localhost:8004/health >/dev/null 2>&1 && echo "✓ aiPlat-app 启动成功 (8004)" && break
    echo "等待... ($i/5)"
    sleep 1
done

# Persist pids for stop.sh (best effort)
PIDS="$CORE_PID $INFRA_PID $PLATFORM_PID $APP_PID ${GATEWAY_PID:-}"
if [ -n "${MINERU_API_PID:-}" ]; then
  PIDS="$PIDS $MINERU_API_PID"
fi
echo "$PIDS" > "$AIPLAT_HOME/logs/pids.txt"

# ===== Step 4a: Enterprise Gateway =====
echo ""
echo "============================================================"
echo "  Step 4a/6: 启动 Enterprise Gateway (飞书/企微/Slack)"
echo "============================================================"

kill_port_if_any 8005

export AIPLAT_GATEWAY_ENABLED="${AIPLAT_GATEWAY_ENABLED:-false}"
if [ "$AIPLAT_GATEWAY_ENABLED" = "true" ]; then
    cd "$PROJECT_ROOT/aiPlat-core"
    nohup "$PY" -c "
from core.gateway import EnterpriseGateway, FeishuAdapter, WeComAdapter, SlackAdapter, get_enterprise_gateway
import asyncio
gw = get_enterprise_gateway()
gw.register('feishu', FeishuAdapter(webhook_url=os.getenv('AIPLAT_FEISHU_WEBHOOK','')))
gw.register('wecom', WeComAdapter(webhook_url=os.getenv('AIPLAT_WECOM_WEBHOOK','')))
gw.register('slack', SlackAdapter(bot_token=os.getenv('AIPLAT_SLACK_BOT_TOKEN','')))
asyncio.run(gw.start())
" > "$AIPLAT_HOME/logs/gateway.log" 2>&1 &
    GATEWAY_PID=$!
    echo "PID: $GATEWAY_PID"
    echo "✓ Enterprise Gateway started"
else
    echo "⊙ Enterprise Gateway 未启用 (AIPLAT_GATEWAY_ENABLED=$AIPLAT_GATEWAY_ENABLED)"
fi

# ===== Step 5: aiPlat-management =====
echo ""
echo "============================================================"
echo "  Step 5/6: 启动 aiPlat-management (端口 8000)"
echo "============================================================"

kill_port_if_any 8000
verify_import "management" "import management.server"

cd "$PROJECT_ROOT/aiPlat-management"
nohup "$PY" -m gunicorn -c gunicorn.conf.py -w 1 --threads 2 management.server:create_app > "$AIPLAT_HOME/logs/management.log" 2>&1 &
MGMT_PID=$!
echo "PID: $MGMT_PID"

sleep 3
for i in 1 2 3 4 5; do
    curl -s --max-time 3 http://localhost:8000/api/dashboard/status >/dev/null 2>&1 && echo "✓ aiPlat-management 启动成功 (8000)" && break
    echo "等待... ($i/5)"
    sleep 1
done
# Management waits up to ~2min for core in its lifespan; don't block start.sh forever.
if ! curl -s --max-time 2 http://localhost:8000/api/dashboard/status >/dev/null 2>&1; then
  echo "⚠ aiPlat-management 健康检查暂未通过（可能仍在等待 core），继续启动前端"
fi

# ===== Step 6: Frontend =====
echo ""
echo "============================================================"
echo "  Step 6/6: 启动前端 (端口 5173)"
echo "============================================================"

kill_port_if_any 5173

cd "$PROJECT_ROOT/aiPlat-management/frontend"

# Clean stale build artifacts to ensure latest code is served
rm -rf dist

# Always rebuild frontend to ensure latest code is served
echo "正在安装前端依赖..."
npm install --silent || { echo "❌ npm install 失败"; exit 1; }

echo "正在构建前端..."
BUILD_LOG=$(mktemp)
npx vite build > "$BUILD_LOG" 2>&1 || {
    cat "$BUILD_LOG"
    rm "$BUILD_LOG"
    echo "❌ 前端构建失败"
    exit 1
}
tail -3 "$BUILD_LOG"
rm "$BUILD_LOG"

nohup "$PY" "$PROJECT_ROOT/aiPlat-management/frontend/proxy_server.py" > "$AIPLAT_HOME/logs/frontend.log" 2>&1 &
FRONTEND_PID=$!
echo "PID: $FRONTEND_PID"

sleep 2
for i in 1 2 3 4 5; do
    curl -s http://localhost:5173/ >/dev/null 2>&1 && echo "✓ 前端启动成功 (5173)" && break
    echo "等待... ($i/5)"
    sleep 1
done

# 保存 PID
echo -e "$CORE_PID\n$INFRA_PID\n$PLATFORM_PID\n$APP_PID\n$MGMT_PID\n$FRONTEND_PID" > "$AIPLAT_HOME/logs/pids.txt"

echo ""
echo "============================================================"
echo "  ✓ 启动完成"
echo "============================================================"
echo ""
echo "服务:"
echo "  - core:        http://localhost:8002"
echo "  - infra:       http://localhost:8001"
echo "  - platform:    http://localhost:8003"
echo "  - app:         http://localhost:8004"
echo "  - management:  http://localhost:8000"
echo "  - 前端:        http://localhost:5173"
if [ -n "${AIPLAT_EVAL_SERVICE_URL:-}" ]; then
  echo "  - eval proxy:  $AIPLAT_EVAL_SERVICE_URL (job plane)"
fi
if [ "${OLLAYA_OK:-0}" = "1" ]; then
  echo "  - ollaya:      $OLLAYA_ENDPOINT (独立裁决 OK)"
else
  echo "  - ollaya:      ⚠ 未就绪 → $OLLAYA_ENDPOINT（小朱/工厂 L1 暂不可用）"
fi
echo ""
echo "停止: ./stop.sh"
