"""
Model Manager - 模型管理器

Manages AI models from three sources:
- config_models: Models from YAML config (read-only)
- local_models: Models from Ollama (dynamic scan)
- external_models: User-added models (JSON storage)
"""

from __future__ import annotations

import asyncio
import logging
import os
import random
import subprocess
from typing import Dict, List, Optional, Any
from datetime import datetime, timezone

try:
    import psutil
    _psutil_available = True
except ImportError:
    psutil = None
    _psutil_available = False

from .schemas import ModelInfo, ModelType, ModelSource, ModelStatus, ModelConfig
from ..base import Status, HealthStatus
from .storage import ExternalModelStorage
from .config_loader import ConfigLoader
from .local_model_scanner import scan_local_models
from .health_checker import HealthChecker


def _write_env_local(key: str, value: str) -> None:
    """Write an env var to ~/.aiplat/.env.local, creating or updating the line.

    Path overridable via AIPLAT_ENV_LOCAL_PATH (infra must stay deployable
    without a fixed ~/.aiplat layout).
    """
    from pathlib import Path
    env_file = Path(os.getenv("AIPLAT_ENV_LOCAL_PATH", str(Path.home() / ".aiplat" / ".env.local")))
    env_file.parent.mkdir(parents=True, exist_ok=True)
    
    lines = env_file.read_text().splitlines() if env_file.exists() else []
    found = False
    for i, line in enumerate(lines):
        if line.startswith(f"{key}=") or line.startswith(f"export {key}="):
            lines[i] = f"{key}={value}"
            found = True
            break
    if not found:
        lines.append(f"{key}={value}")
    env_file.write_text("\n".join(lines) + "\n")


# ── Provider capability registry (mirrors get_providers() for sync access in scoring) ──
_PROVIDER_CAPABILITIES = {
    "deepseek": {"chat", "reasoning"},
    "openai": {"chat", "embedding", "image", "audio"},
    "anthropic": {"chat"},
    "ollama": {"chat", "embedding"},
    "local-embedding": {"embedding"},
    "custom": {"chat", "embedding"},
}

# API providers — always available, no local file check.
# Derived from config/providers.yaml (type=external) so adding a provider is
# zero-code; hardcoded set is only the fallback when the YAML is missing.
_API_PROVIDERS_FALLBACK = frozenset({"openai", "deepseek", "anthropic", "openrouter"})
_api_provider_cache: Dict[str, tuple] = {}  # "ids" -> (frozenset, ts)


def _api_provider_ids() -> frozenset:
    """IDs of external (API) providers — YAML-driven, cached 5 min.

    Mirrors get_providers() semantics for the sync hot paths
    (_get_has_local_file / _get_deployment_type): a provider registered as
    type=external in providers.yaml is treated as API-backed (no local file
    concept), so new providers need zero code changes.
    """
    import time as _t
    now = _t.time()
    cached = _api_provider_cache.get("ids")
    if cached and now - cached[1] < 300:
        return cached[0]
    ids: set = set()
    try:
        import yaml as _yaml
        from pathlib import Path as _P
        cfg_path = _P(__file__).resolve().parents[3] / "config" / "providers.yaml"
        if cfg_path.exists():
            data = _yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
            for p in data.get("providers", []):
                if (isinstance(p, dict) and p.get("enabled", True)
                        and p.get("type") == "external" and p.get("id")):
                    ids.add(p["id"])
    except Exception:  # noqa: BLE001 — fall back to hardcoded set
        pass
    result = frozenset(ids) if ids else _API_PROVIDERS_FALLBACK
    _api_provider_cache["ids"] = (result, now)
    return result

# ── Platform resources (cached, TTL 5s) ──
from dataclasses import dataclass as _dc

@_dc
class PlatformResources:
    """PlatformResources。"""
    ram_bytes: int            # available RAM (soft scoring / pressure)
    vram_bytes: int           # Apple=vram==ram, NVIDIA=nvidia-smi, no-GPU=0
    gpu_vendor: Optional[str] # "apple" | "nvidia" | "amd" | None
    gpu_compatible: bool
    cpu_cores: int
    disk_free_bytes: int
    ram_total_bytes: int = 0  # physical total — hard filter for local Ollama budget
    _collected_at: float = 0.0

_RESOURCE_CACHE: Optional[tuple] = None
_RESOURCE_CACHE_TTL = 5.0


def collect_platform_resources() -> PlatformResources:
    """采集平台资源，带 5s TTL 缓存。Apple Silicon 统一内存架构下 vram=ram。"""
    global _RESOURCE_CACHE
    import time as _time
    now = _time.time()
    if _RESOURCE_CACHE and now - _RESOURCE_CACHE[0] < _RESOURCE_CACHE_TTL:
        return _RESOURCE_CACHE[1]

    import platform as _platform

    ram_avail = psutil.virtual_memory().available if _psutil_available else 0
    ram_total = psutil.virtual_memory().total if _psutil_available else 0
    disk = psutil.disk_usage("/").free if _psutil_available else 0
    cpu = os.cpu_count() or 1

    sys_name = _platform.system()
    machine = _platform.machine()

    if sys_name == "Darwin" and machine == "arm64":
        # Unified memory: VRAM budget tracks total RAM, not momentary available.
        gpu_vendor, vram, gpu_compatible = "apple", (ram_total or ram_avail), True
    elif sys_name == "Linux":
        vram, gpu_vendor = _detect_nvidia_gpu()
        gpu_compatible = gpu_vendor is not None
    else:
        vram, gpu_vendor, gpu_compatible = 0, None, False

    res = PlatformResources(
        ram_bytes=ram_avail or 0,
        vram_bytes=vram or 0,
        gpu_vendor=gpu_vendor,
        gpu_compatible=gpu_compatible,
        cpu_cores=cpu,
        ram_total_bytes=ram_total or 0,
        disk_free_bytes=disk or 0,
        _collected_at=now,
    )
    _RESOURCE_CACHE = (now, res)
    return res


def _detect_nvidia_gpu() -> tuple:
    """检测 NVIDIA GPU 和可用显存。无 NVIDIA 时返回 (0, None)。"""
    try:
        import pynvml
        pynvml.nvmlInit()
        handle = pynvml.nvmlDeviceGetHandleByIndex(0)
        info = pynvml.nvmlDeviceGetMemoryInfo(handle)
        return info.free, "nvidia"
    except Exception:
        return 0, None


def _extract_base_name(full_name: str) -> str:
    """提取 Ollama 模型基础名（去除量化后缀）。
    先按 ':' 分割 repo:tag，只对 tag 部分去量化后缀。
    'qwen2.5-coder:7b-q8_0' -> 'qwen2.5-coder:7b'
    'mistral:7b-v0.3-q4_K_M' -> 'mistral:7b-v0.3'
    """
    if ":" not in full_name:
        return full_name

    import re
    repo, tag = full_name.split(":", 1)
    clean = re.sub(r'-[qQ][0-9a-zA-Z_]+$', '', tag)    # -q4_K_M, -Q8_0
    clean = re.sub(r'-[fF][pP][0-9]+$', '', clean)      # -fp16, -FP32
    clean = re.sub(r'-[iI][0-9]+$', '', clean)          # -i1, -I8
    return f"{repo}:{clean}" if clean else repo


# ═══ 硬过滤 + 软过滤 + 评分（模块级辅助函数） ═══

# ── 用途 prefer 标签 → 模型 strength_areas 标签的别名映射 ──
_CAPABILITY_ALIASES = {
    "chat":      {"chat", "instruction_following", "fact_lookup", "multi_doc_synthesis", "long_form_summary"},
    "code":      {"code", "code_generation"},
    "reasoning": {"reasoning"},
}


def _capability_profile_for(model_name: str, profile_data: dict = None) -> dict:
    """选模富画像：经 capability_profile SSOT 合并（YAML 种子 + DB 证据/人工）。"""
    try:
        from .capability_profile import resolve_capability_profile

        # None → resolve 内自动加载 llm_profile；勿传 {} 否则跳过 YAML
        return resolve_capability_profile(model_name, profile_data=profile_data)
    except Exception:
        logging.getLogger(__name__).debug(
            "resolve_capability_profile failed for %s", model_name, exc_info=True
        )
        caps = (profile_data or {}).get("model_capabilities", {}) or {}
        seed = caps.get(model_name) if isinstance(caps, dict) else None
        return dict(seed) if isinstance(seed, dict) else {}


def _get_model_caps(m, profile_data: dict = None) -> set:
    """合并模型自身能力 + provider 级能力 + 画像 strength_areas。"""
    caps = set(m.capabilities or ["chat"]) | set(m.tags or [])
    provider_caps = _PROVIDER_CAPABILITIES.get(m.provider, set())
    caps |= provider_caps
    if profile_data:
        mc = _capability_profile_for(m.name, profile_data)
        caps |= set(mc.get("strength_areas", []) or [])
    return caps


def _local_max_ram_ratio(profile_data: dict | None = None) -> float:
    """Max fraction of total RAM a local Ollama/LM Studio model may occupy.

    Unified-memory Macs need headroom for OS + browser + KV cache. Default 0.40
    blocks gemma4:12b (~7.6GB) on 16GB hosts while still allowing coder:7b (~4.7GB).
    """
    try:
        fb = (profile_data or {}).get("fallback") or {}
        ratio = float(fb.get("local_max_ram_ratio") or 0.40)
    except Exception:
        ratio = 0.40
    try:
        import os as _os
        env = (_os.getenv("AIPLAT_LOCAL_MAX_RAM_RATIO") or "").strip()
        if env:
            ratio = float(env)
    except Exception:
        pass  # noqa: cleanup-best-effort
    return max(0.15, min(0.85, ratio))


def _hard_filter(model, res: PlatformResources, profile_data: dict | None = None) -> tuple:
    """物理硬约束。返回 (通过: bool, 原因: str)。永不放宽。"""
    if not model.enabled:
        return False, "disabled"

    if model.size is None:
        return True, "ok (unknown size)"
    if model.size == 0:
        return True, "ok"  # API model

    provider = (getattr(model, "provider", "") or "").lower()
    ds = _derive_model_state(model)
    # Ollama/LM Studio share host unified memory — do NOT skip RAM checks.
    # Old "external process" bypass let 7–12GB models load on 16GB Macs and wedge.
    # Apply budget for any sized local runner (hot/cold/unavailable-but-sized).
    is_local_runner = (
        ds in ("local_hot", "local_cold")
        or provider in ("ollama", "lmstudio", "omlx")
    )
    if is_local_runner and model.size > 0:
        ratio = _local_max_ram_ratio(profile_data)
        # Budget against physical total RAM — available fluctuates and would
        # falsely reject 3b/7b under transient pressure.
        total = int(getattr(res, "ram_total_bytes", 0) or 0) or int(res.ram_bytes or 0)
        budget = int(total * ratio) if total else 0
        if budget > 0 and model.size > budget:
            return False, (
                f"local model {model.size/1e9:.1f}GB exceeds "
                f"{ratio:.0%} of RAM ({budget/1e9:.1f}GB budget / "
                f"{total/1e9:.1f}GB total) — would wedge Ollama"
            )
        if ds in ("local_hot", "local_cold"):
            return True, "ok (local within ram budget)"
        # provider-tagged but derive said unavailable: still size-ok for selection
        # if file check flickers; capability/health filters handle missing files.
        if provider in ("ollama", "lmstudio", "omlx"):
            return True, "ok (local provider within ram budget)"

    if model.size > res.ram_bytes:
        return False, (f"requires {model.size/1e9:.1f}GB RAM, "
                       f"only {res.ram_bytes/1e9:.1f}GB available")

    if res.vram_bytes > 0 and model.size > res.vram_bytes:
        return False, (f"requires {model.size/1e9:.1f}GB VRAM, "
                       f"only {res.vram_bytes/1e9:.1f}GB available")

    if not model.is_downloaded and model.size > res.disk_free_bytes:
        return False, (f"requires {model.size/1e9:.1f}GB disk to download, "
                       f"only {res.disk_free_bytes/1e9:.1f}GB free")

    return True, "ok"


def _filter_capability(model, purpose: str, profile: dict, profile_data: dict = None) -> bool:
    """Requirement-driven capability matching via capability_profile SSOT.

    Replaces the old prefer/avoid/prefer_local/prefer_external logic.
    Engine derives suitability from model capabilities vs task requirements.
    """
    caps = _get_model_caps(model, profile_data)
    # Always require chat type (all pipeline models are chat)
    require_type = profile.get("require", {}).get("type", "chat")
    if require_type and require_type not in caps:
        return False
    model_caps_data = _capability_profile_for(model.name, profile_data)
    require = profile.get("require", {})
    if require.get("reasoning_quality", 0) > 0:
        if model_caps_data.get("reasoning_quality", 1) < require["reasoning_quality"]:
            return False
    if require.get("context_window", 0) > 0:
        if model_caps_data.get("context_window", 1) < require["context_window"]:
            return False
    if require.get("hallucination_max", 1.0) < 1.0:
        if model_caps_data.get("hallucination_rate", 1.0) > require["hallucination_max"]:
            return False
    # Evidence: code 弱点 — reasoner/空 content 类硬过滤；仅 structured_file_output
    # 且仍标 strength code_generation 的（如 deepseek-chat 历史证据）改走打分惩罚（§6d），
    # 禁止一刀切导致 code_gen 只剩本地 coder（工厂假完成「任务已完成」）。
    _purpose = str(purpose or "").strip().lower()
    if _purpose in ("code_gen", "code"):
        _weak = set(model_caps_data.get("weakness_areas") or [])
        _strength = set(model_caps_data.get("strength_areas") or [])
        if "code_generation" in _weak:
            return False
        if "structured_file_output" in _weak and "code_generation" not in _strength:
            return False
    return True


def _filter_latency(model) -> bool:
    """延迟过滤。取不到数据不放行。"""
    try:
        from .latency_tracker import get_latency_tracker
        return get_latency_tracker().p95_latency_seconds(model.name) <= 30
    except Exception:
        logging.getLogger(__name__).warning("latency filter failed closed", exc_info=True)
        return False


def _is_local_model(model) -> bool:
    """True for on-host runners (Ollama / LM Studio / oMLX) or source=local."""
    src = getattr(getattr(model, "source", None), "value", None)
    if src is None:
        src = getattr(model, "source", "") or ""
    if str(src).lower() == "local":
        return True
    provider = (getattr(model, "provider", "") or "").lower()
    return provider in ("ollama", "lmstudio", "omlx")


def _get_scoring_weights(purpose: str, profile_data: dict) -> dict:
    """Read scoring weights from profile. 'weights' key (v3) takes priority, 'scoring_weights' (v2) as fallback."""
    default = {
        "reasoning": 1.0,
        "quality": 1.0,
        "latency": -1.0,
        "api_credential": 3.0,
        "resource_pressure": 1.0,
        "gpu_compat": 1.0,
        "concurrency": 1.0,
        "cost": -1.0,
    }
    profile = profile_data.get("purpose_profiles", {}).get(purpose, {})
    weights = profile.get("weights") or profile.get("scoring_weights") or {}
    return {**default, **weights}


# ── Model runtime state (v3: replaces all provider-specific checks) ──

_MODEL_STATE_CACHE: Dict[str, tuple] = {}
_MODEL_SIZE_CACHE: Dict[str, tuple] = {}


def _get_has_local_file(model, mgr=None) -> bool:
    """Check if a local model exists on disk (from adapters cache or /api/show)."""
    import time as _time, json as _json
    provider = getattr(model, 'provider', '') or ''
    if provider in _api_provider_ids():
        return True

    # Check models_json cache from adapters table
    name = getattr(model, 'name', '')
    if name:
        cache_key = f"file:{name}"
        cached = _MODEL_STATE_CACHE.get(cache_key)
        if cached and _time.time() - cached[1] < 3600:
            return cached[0]

    # Try /api/show (lightweight, does NOT load model)
    try:
        import urllib.request as _ur
        base = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        req = _ur.Request(f"{base.rstrip('/')}/api/show", data=_json.dumps({"name": name}).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with _ur.urlopen(req, timeout=5) as resp:
            data = _json.loads(resp.read())
            has = bool(data)
            # Also capture size for later use
            if has and data.get("size"):
                _MODEL_SIZE_CACHE[name] = (data["size"], _time.time())
            _MODEL_STATE_CACHE[f"file:{name}"] = (has, _time.time())
            return has
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

    _MODEL_STATE_CACHE[f"file:{name}"] = (False, _time.time())
    return False


def _get_is_loaded_in_memory(model) -> bool:
    """Check if a local model is loaded in Ollama memory (from /api/ps cache)."""
    import time as _time, json as _json
    name = getattr(model, 'name', '')
    if not name:
        return False
    cache_key = f"mem:{name}"
    cached = _MODEL_STATE_CACHE.get(cache_key)
    if cached and _time.time() - cached[1] < 30:
        return cached[0]

    try:
        import urllib.request as _ur
        base = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        with _ur.urlopen(f"{base.rstrip('/')}/api/ps", timeout=3) as resp:
            data = _json.loads(resp.read())
            loaded = {m["name"] for m in data.get("models", []) if m.get("name")}
            is_loaded = name in loaded
            _MODEL_STATE_CACHE[cache_key] = (is_loaded, _time.time())
            return is_loaded
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

    _MODEL_STATE_CACHE[cache_key] = (False, _time.time())
    return False


def _derive_model_state(model, mgr=None) -> str:
    """Derive deployment state: api | local_hot | local_cold | unavailable.

    API providers short-circuit — no local file check needed.
    """
    provider = getattr(model, 'provider', '') or ''

    # 1. API providers — always available, no local file concept
    if provider in _api_provider_ids():
        return "api"

    # 2. Local models — check file existence first
    if not _get_has_local_file(model):
        return "unavailable"

    # 3. File exists — check if loaded in memory
    if _get_is_loaded_in_memory(model):
        return "local_hot"

    return "local_cold"


def _fill_model_size(model, mgr=None) -> None:
    """Fill model.size for local models that have size=0.

    Checks models_json cache first, then /api/show (lightweight, one-time).
    Result cached for 3600s.
    """
    import time as _time, json as _json
    name = getattr(model, 'name', '')
    if not name:
        return
    size = getattr(model, 'size', 0) or 0
    if size > 0:
        return  # already known

    # Check size cache
    cached = _MODEL_SIZE_CACHE.get(name)
    if cached and _time.time() - cached[1] < 3600:
        model.size = cached[0]
        return

    # Try /api/show
    try:
        import urllib.request as _ur
        base = os.getenv("OLLAMA_HOST", "http://localhost:11434")
        req = _ur.Request(f"{base.rstrip('/')}/api/show", data=_json.dumps({"name": name}).encode(), headers={"Content-Type": "application/json"}, method="POST")
        with _ur.urlopen(req, timeout=5) as resp:
            data = _json.loads(resp.read())
            if data.get("size"):
                model.size = data["size"]
                _MODEL_SIZE_CACHE[name] = (data["size"], _time.time())
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)


# ── Scoring (v3: deployment_type driven, zero provider hardcoding) ──


def _score_model(
    model, purpose: str, profile: dict,
    res: PlatformResources, preferences: dict, profile_data: dict,
    best_api_model=None,
) -> int:
    """Unified scoring (v3): deployment_type driven, zero provider hardcoding."""
    weights = _get_scoring_weights(purpose, profile_data)
    score = 0

    # ── Pre-score: fill model size for local models with size=0 ──
    _fill_model_size(model)

    # ── Derive deployment state ──
    _ds = _derive_model_state(model)

    # 0. Unknown size penalty (not for API or local models)
    if model.size is None and _ds != "api":
        score -= 150

    # 0b. Cold-start penalty: local models not pre-loaded (~disk load time)
    if _ds == "local_cold":
        _size = (model.size or 0) or 0
        if _size > 0:
            startup_sec = max(1, _size / (100 * 1024 * 1024))  # ~100MB/s disk
            score -= min(30, int(startup_sec * 0.5))
        else:
            score -= 15  # unknown size, conservative estimate

    # 1. Resource pressure
    _size = (model.size or 0) or 0
    if _size > 0:
        ratio = _size / max(res.ram_bytes, 1)
        penalty = 0
        if ratio > 0.8:       penalty = -100
        elif ratio > 0.5:     penalty = -30
        elif ratio > 0.3:     penalty = -10
        score += int(penalty * weights.get("resource_pressure", 1.0))

    # 2. Source bias: REMOVED — replaced by quality-gated local preference (see #15)

    # 3. env var override — absolute priority
    score += 500 if preferences.get("env_var_model") == model.name else 0

    # 4. YAML model_overrides
    score += 80 if preferences.get("override_model") == model.name else 0

    # 5. GPU compatibility
    gpu_score = 0
    if model.supports_gpu and res.gpu_compatible:
        gpu_score = 50
    elif not res.gpu_compatible and _size > 4 * 1024 * 1024 * 1024:
        gpu_score = -50  # large model, no GPU
    score += int(gpu_score * weights.get("gpu_compat", 1.0))

    # 6. Reasoning quality (capability_profile SSOT: YAML seed + evidence/human)
    model_caps_data = _capability_profile_for(model.name, profile_data)
    reasoning_quality = model_caps_data.get("reasoning_quality", 1)
    reasoning_score = 0
    if reasoning_quality >= 5:   reasoning_score = 100
    elif reasoning_quality >= 4: reasoning_score = 60
    elif reasoning_quality >= 3: reasoning_score = 35
    elif reasoning_quality >= 2: reasoning_score = 15
    require = profile.get("require", {})
    if require.get("reasoning_quality", 0) and reasoning_quality >= require["reasoning_quality"]:
        reasoning_score += 30
    score += int(reasoning_score * weights.get("reasoning", 1.0))

    # 6b. Hallucination penalty
    hallucination_rate = model_caps_data.get("hallucination_rate", 0.10)
    hallucination_penalty = 0
    if hallucination_rate > 0.08:   hallucination_penalty = -60
    elif hallucination_rate > 0.05: hallucination_penalty = -20
    if require.get("hallucination_max", 1.0) < 1.0:
        if hallucination_rate > require["hallucination_max"]:
            hallucination_penalty -= 40
    score += hallucination_penalty

    # 6c. Context window bonus
    context_window = model_caps_data.get("context_window", 4096)
    if require.get("context_window", 0) and context_window >= require["context_window"]:
        score += 20

    # 6d. Declared weaknesses (seed + evidence). long_prompt_local: local stall;
    #     structured_file_output / code_generation: empty/length on code purposes.
    _src = getattr(model.source, "value", "") if hasattr(model.source, "value") else ""
    _weaknesses = set(model_caps_data.get("weakness_areas") or [])
    if _src == "local" and "long_prompt_local" in _weaknesses:
        score -= int(40 * abs(weights.get("latency", -1.0)))
    _purpose = str(purpose or "").strip().lower()
    if _purpose in ("code_gen", "code"):
        if "structured_file_output" in _weaknesses:
            score -= 80
        if "code_generation" in _weaknesses:
            score -= 60

    # 7. Latency: API network overhead + local model size (generation wall time).
    #    weights["latency"] is negative (latency is a negative factor); the
    #    penalty value is also negative — multiply by abs(weight) so the
    #    combination stays a penalty (P0-1 sign fix: -20 × -2.5 must be -50).
    #    Previously only API got a latency penalty; large local models (e.g.
    #    gemma4:12b) then won skill_execution on reasoning when free RAM looked OK.
    #    Also score declared size when state is unavailable (no Ollama on CI) —
    #    otherwise heavy locals tie mid-tier coders and flaky CI picks gemma.
    latency_penalty = 0
    if _ds == "api":
        latency_penalty = -20
    elif _ds in ("local_hot", "local_cold") or (_src == "local" and _ds == "unavailable"):
        # Quantized "12b" often lands ~7–8GB on disk but still wedges Ollama under
        # long agent/skill prompts — treat ≥7GB as heavy, not mid-tier.
        size_gb = ((model.size or 0) or 0) / (1024 ** 3)
        if size_gb >= 12:
            latency_penalty = -45
        elif size_gb >= 7:
            latency_penalty = -35
        elif size_gb >= 5:
            latency_penalty = -18
        elif size_gb >= 3:
            latency_penalty = -6
    score += int(latency_penalty * abs(weights.get("latency", -1.0)))

    # 8. Load: concurrency pressure (v3 new)
    load_penalty = 0
    if _ds in ("local_hot", "local_cold"):
        try:
            _c = _get_is_loaded_in_memory(model)
            if _c:
                from infra.management.model.manager import _MODEL_STATE_CACHE as _msc
                import time as _t
                mem_cached = _msc.get(f"mem:{model.name}")
                if mem_cached and _t.time() - mem_cached[1] < 30:
                    # rough estimate: loaded model = potentially busy
                    pass
        except Exception:
            logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)
    score += load_penalty

    # 9. API credential check (deployment_type aware)
    if _ds == "api":
        has_creds = False
        if hasattr(model, 'config') and model.config:
            env_name = getattr(model.config, 'api_key_env', '') or ''
            if env_name and os.getenv(env_name, "").strip():
                has_creds = True
            adapter_id = getattr(model.config, 'adapter_id', '') or ''
            if adapter_id:
                has_creds = True
        if not has_creds:
            score += int(-300 * weights.get("api_credential", 3.0))

    # 10. Quality feedback (-80 ~ +80)
    try:
        from .quality_validator import get_quality_tracker
        qs = get_quality_tracker().get(model.name, purpose)
        score += int(qs * 80 * weights.get("quality", 1.0))
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

    # 11. Historical latency
    try:
        from .latency_tracker import get_latency_tracker
        p95 = get_latency_tracker().p95_latency_seconds(model.name)
    except Exception:
        p95 = 5
    hist_latency_penalty = 0
    if p95 > 10:    hist_latency_penalty = -40
    elif p95 > 5:   hist_latency_penalty = -20
    score += int(hist_latency_penalty * abs(weights.get("latency", -1.0)))

    # 12. Concurrency capacity
    max_cc = getattr(model, 'max_concurrency', 0) or 0
    concurrency_score = 0
    if max_cc >= 50:    concurrency_score = 30
    elif max_cc >= 10:  concurrency_score = 15
    score += int(concurrency_score * weights.get("concurrency", 1.0))

    # 13. Cost (same sign rule as latency: cost weight is negative, penalty × abs(weight))
    model_costs = profile_data.get("model_cost", {})
    cost = model_costs.get(model.name, 0.0) if model_costs else 0.0
    if cost > 0.01:   score += int(-10 * abs(weights.get("cost", -1.0)))
    elif cost > 0.001: score += int(-5 * abs(weights.get("cost", -1.0)))

    # 14. Dynamic boost: real-world performance
    score += _calculate_dynamic_boost(model.name, profile_data)

    # 15. Quality-gated local preference: local-first when comparable to best API model.
    #     Administrative override (prefer_local in YAML) already applied +120 above;
    #     skip quality gate in that case.
    src = getattr(model.source, 'value', '') if hasattr(model.source, 'value') else ''
    if src == "local":
        prefer_local = profile.get("prefer_local", False)
        if not prefer_local:
            if best_api_model is not None:
                # Mixed env: only add bonus if quality is comparable
                if _has_sufficient_data(model, min_successes=5):
                    if _within_quality_band(model, best_api_model, profile_data):
                        score += 20
                # Data insufficient → no bonus, API wins on merit
            else:
                # Pure offline env (no API model to compare) → auto-prefer local
                score += 20

    return score


def _has_sufficient_data(model, min_successes: int = 5) -> bool:
    """Check if model has enough runtime data for quality comparison.

    Returns True if success_count >= min_successes in model_health_store.
    Models with insufficient data are not eligible for quality-gated preference.
    """
    try:
        from infra.management.model.model_health_store import get_model_health_store
        health = get_model_health_store().get_health(model.name)
        if not health:
            return False
        return health.get("success_count", 0) >= min_successes
    except Exception:
        return False


def _within_quality_band(local_model, best_api_model, profile_data) -> bool:
    """Check if local model quality is within tolerance of the best API model.

    Three conditions must ALL be satisfied:
      1. Success rate gap ≤ 20 percentage points
      2. P95 latency ≤ 3× the best API model's P95
      3. Reasoning quality gap ≤ 1 tier (capability_profile SSOT)
    """
    # 1. Success rate comparison
    try:
        from infra.management.model.model_health_store import get_model_health_store
        store = get_model_health_store()
        lh = store.get_health(local_model.name) or {}
        ah = store.get_health(best_api_model.name) or {}

        l_total = lh.get("success_count", 0) + lh.get("failure_count", 0)
        a_total = ah.get("success_count", 0) + ah.get("failure_count", 0)
        l_rate = lh.get("success_count", 0) / max(l_total, 1)
        a_rate = ah.get("success_count", 0) / max(a_total, 1)

        if l_rate < a_rate - 0.20:
            return False
    except Exception:
        return False  # Cannot compare → conservative: not in band

    # 2. P95 latency comparison
    try:
        from infra.management.model.latency_tracker import get_latency_tracker
        tracker = get_latency_tracker()
        l_p95 = tracker.p95_latency_seconds(local_model.name)
        a_p95 = tracker.p95_latency_seconds(best_api_model.name)
        if l_p95 > a_p95 * 3:
            return False
    except Exception:
        logging.getLogger(__name__).debug("swallowing non-critical exception", exc_info=True)

    # 3. Reasoning quality comparison (capability_profile SSOT)
    l_qual = _capability_profile_for(local_model.name, profile_data).get(
        "reasoning_quality", 1
    )
    a_qual = _capability_profile_for(best_api_model.name, profile_data).get(
        "reasoning_quality", 1
    )
    if l_qual < a_qual - 1:
        return False

    return True


def _calculate_dynamic_boost(model_name: str, profile_data: dict = None) -> float:
    """Dynamic scoring factor from ModelHealthStore (range [-10, +10]).

    Returns 0 on cold start (no health data yet), ensuring static
    factors from llm_profile.yaml remain the primary signal.
    """
    try:
        from infra.management.model.model_health_store import get_model_health_store
        health = get_model_health_store().get_health_score(model_name)
    except Exception:
        return 0.0

    if not health:
        return 0.0

    calls = health.get("call_count", 0)
    if calls == 0:
        return 0.0

    success_rate = health.get("success_count", 0) / calls
    failure_rate = health.get("failure_count", 0) / calls
    avg_latency = health.get("avg_latency_ms", 1000.0)
    biz = health.get("business_score", 0.5)

    # Min-Max normalization — all sub-scores in bounded ranges
    health_bonus = success_rate * 15.0                          # [0, +15] — strengthened quality signal
    failure_penalty = -min(15.0, failure_rate * 30.0)           # [-15, 0] — strengthened quality signal
    business_bonus = max(-5.0, min(5.0, (biz - 0.5) * 10.0))   # [-5, +5]

    base_ms, max_ms = 800.0, 5000.0
    if avg_latency > base_ms:
        ratio = (avg_latency - base_ms) / (max_ms - base_ms)
        latency_penalty = -min(10.0, ratio * 10.0)              # [-10, 0]
    else:
        latency_penalty = 0.0

    # P2 exploration: cold-start bonus is config-driven (llm_profile
    # model_exploration.cold_bonus/cold_threshold); default 2.0 / 5 keeps
    # the original stable-first behaviour.
    _expl = (profile_data or {}).get("model_exploration", {}) or {}
    _cold_bonus = float(_expl.get("cold_bonus", 2.0))
    _cold_thresh = int(_expl.get("cold_threshold", 5))
    exploration_bonus = _cold_bonus if calls < _cold_thresh else 0.0

    return max(-10.0, min(10.0,
        health_bonus + failure_penalty + business_bonus
        + latency_penalty + exploration_bonus))


class ModelManager:
    """模型管理器"""
    
    def __init__(self, config: Dict[str, Any] = None):
        """初始化。

        Args:
            config: config 参数。
        """
        self.config = config or {}
        self._models: Dict[str, ModelInfo] = {}
        self._providers: Dict[str, Any] = {}
        self._local_scanned = False
        
        # 初始化组件
        config_path = self.config.get("config_path")
        data_path = self.config.get("data_path")
        
        self._config_loader = ConfigLoader(config_path)
        self._storage = ExternalModelStorage(data_path)
        self._health_checker = HealthChecker()
        self._local_endpoints: List[str] = []
        self._recent_failures: Dict[str, List[bool]] = {}  # model_name → [success/fail bools, last 20]
        self._first_failure_at: Dict[str, float] = {}  # model_name → timestamp of first failure
        self._failure_ttl = 300  # 5 minutes auto-recovery
        
        # 加载所有模型
        self._load_all_models()
    
    def _load_all_models(self):
        """加载所有模型"""
        # 1. 加载适配器 + 环境变量发现的模型
        config_models = self._config_loader.load()
        seen_names = set()
        for model in config_models:
            self._models[model.id] = model
            seen_names.add(model.name)
        
        # 2. Scan local Ollama / LM Studio / vLLM models (always, not just when empty)
        try:
            import concurrent.futures as _cfutures
            _pool = _cfutures.ThreadPoolExecutor(max_workers=1)
            try:
                _future = _pool.submit(self._scan_local_models_sync)
                _future.result(timeout=10.0)
            finally:
                # wait=True after result() timeout joins a hung Ollama scan forever
                # (blocks ReAct after generate success).
                _pool.shutdown(wait=False, cancel_futures=True)
        except Exception as e:
            logging.debug(str(e), exc_info=True)
        # 3. 补全所有模型的 size / is_downloaded / supports_gpu
        try:
            self._resolve_model_sizes()
        except Exception as e:
            logging.debug(str(e), exc_info=True)

    def _resolve_model_sizes(self) -> None:
        """补全所有模型的 size、quantization、is_downloaded、supports_gpu 字段。
        规则：
          - API 模型 (openai/deepseek/anthropic) → size=0, is_downloaded=True
          - Ollama 模型 → 从已扫描的同系列模型中匹配：
            · 优先精确匹配（名称完全相同）
            · 否则取同名基础型号中 size 最小的变体（保守策略）
          - 其余 → 保持原值
        """
        # 1. 构建 Ollama 变体索引: base_name → [{full_name, size, quantization}]
        ollama_variants: dict = {}
        for m in self._models.values():
            if not (m.size and m.size > 0 and m.source.value == "local" and m.provider == "ollama"):
                continue
            base = _extract_base_name(m.name)
            ollama_variants.setdefault(base, []).append({
                "full_name": m.name,
                "size": m.size,
                "quantization": getattr(m, 'quantization', None),
            })

        # 2. 补全所有模型
        for m in self._models.values():
            if m.size is not None and m.size > 0:
                continue

            # 优先尝试匹配 Ollama 已扫描的模型（覆盖 provider 字段的误判）
            base = _extract_base_name(m.name)
            variants = ollama_variants.get(base, [])
            if variants:
                exact = next((v for v in variants if v["full_name"] == m.name), None)
                if exact:
                    m.size = exact["size"]
                    m.quantization = exact["quantization"]
                else:
                    smallest = min(variants, key=lambda v: v["size"])
                    m.size = smallest["size"]
                    m.quantization = smallest["quantization"]
                    logging.info("Model %s: matched to %s (smallest variant, %.1fGB)",
                                 m.name, smallest["full_name"], smallest["size"] / 1e9)
                m.is_downloaded = any(v["full_name"] == m.name for v in variants)
                m.supports_gpu = True
                # 修正适配器注册时的类型/provider 误判
                if m.provider not in ("ollama",) and any(v["full_name"] == m.name for v in variants):
                    # 查找对应的 LOCAL 模型获取正确的 provider/type
                    for local_m in self._models.values():
                        if local_m.source.value == "local" and local_m.provider == "ollama" and local_m.name == m.name:
                            m.provider = "ollama"
                            m.type = local_m.type
                            break
                continue

            # 无 Ollama 匹配 → 按 provider 设默认值
            if m.provider in ("openai", "deepseek", "anthropic", "openrouter"):
                m.size = 0
                m.is_downloaded = True
                m.supports_gpu = False
            elif m.provider == "ollama":
                m.size = 0
                m.is_downloaded = False
                m.supports_gpu = True
                logging.warning("Model %s: no Ollama variant found, size unknown", m.name)

    async def initialize(self):
        """异步初始化 - 扫描本地模型"""
        await self._scan_local_models()
    
    async def _scan_local_models(self):
        """Scan local model endpoints (Ollama, LM Studio, oMLX, etc.)."""
        try:
            endpoints = self._config_loader.get_local_scan_endpoints()
            if not endpoints:
                return
            self._local_endpoints = endpoints
            local_models = await scan_local_models(endpoints)
            for model in local_models:
                # 按名称去重：同名的适配器模型已存在 → 合并 size/status，不创建重复条目
                existing = self._find_model_by_name(model.name)
                if existing is not None:
                    if not existing.size or existing.size == 0:
                        existing.size = getattr(model, 'size', None) or existing.size
                    if getattr(model, 'quantization', None):
                        existing.quantization = model.quantization
                    existing.is_downloaded = True
                    existing.supports_gpu = True
                    # 修正适配器注册时的 source/provider/type 误判
                    if existing.source != model.source:
                        existing.source = model.source
                    if model.provider and existing.provider in ("deepseek", "openai", "anthropic"):
                        existing.provider = model.provider
                    if model.type and model.type != existing.type:
                        existing.type = model.type
                    continue  # 不重复添加
                if model.id not in self._models:
                    self._models[model.id] = model
            # Sync scanned models to adapter table for management UI visibility
            try:
                await self._sync_local_to_adapter(local_models, endpoints)
            except Exception as e:
                logging.debug("Ollama→adapter sync skipped: %s", str(e)[:200], exc_info=True)
        except Exception as e:
            logging.warning("Local model scan failed: %s", str(e)[:300], exc_info=True)

    async def _sync_local_to_adapter(self, local_models, endpoints):
        """同步本地扫描结果（Ollama/LM Studio/oMLX/vLLM）到适配器表。
        
        使管理 UI 可统一管理所有本地模型（启用/禁用/配置）。
        Ollama 模型的 size/quantization 从 API 获取；
        OpenAI 兼容端点（vLLM 等）的 size 留空，由 _resolve_model_sizes() 后续补全。
        """
        import json as _json
        import sqlite3
        import time as _time
        import os as _os

        from .paths import execution_db_path as _execution_db_path
        db_path = _execution_db_path()
        if not db_path or not _os.path.isfile(db_path):
            return

        ollama_base = endpoints[0] if endpoints else ""
        now = _time.time()

        conn = sqlite3.connect(db_path, timeout=5.0)
        try:
            for model in local_models:
                provider = model.provider or "local-scan"
                adapter_id = f"local-scan:{provider}:{model.name}"
                size_str = f"{model.size/1e9:.1f}GB" if model.size else "unknown"
                quantization = getattr(model, 'quantization', None)
                metadata = {
                    "source": "local_scan",
                    "provider": provider,
                }
                if model.size:
                    metadata["size"] = model.size
                if quantization:
                    metadata["quantization"] = quantization
                # Preserve existing capability_profile layers on resync
                try:
                    prev = conn.execute(
                        "SELECT metadata_json FROM adapters WHERE adapter_id=?",
                        (adapter_id,),
                    ).fetchone()
                    if prev and prev[0]:
                        old_meta = _json.loads(prev[0]) if isinstance(prev[0], str) else dict(prev[0] or {})
                        if isinstance(old_meta, dict) and old_meta.get("capability_profile"):
                            metadata["capability_profile"] = old_meta["capability_profile"]
                except Exception:
                    logging.getLogger(__name__).debug(
                        "preserve capability_profile skipped", exc_info=True
                    )
                models_json = _json.dumps([{"name": model.name}])
                conn.execute(
                    """INSERT INTO adapters(
                        adapter_id, name, provider, description, status,
                        api_key, api_base_url, organization_id,
                        api_key_enc, api_key_kid,
                        models_json, rate_limit_json, retry_config_json, metadata_json,
                        created_at, updated_at
                    ) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                    ON CONFLICT(adapter_id) DO UPDATE SET
                        name=excluded.name, provider=excluded.provider,
                        description=excluded.description,
                        status=excluded.status,
                        api_key=excluded.api_key,
                        api_base_url=excluded.api_base_url,
                        organization_id=excluded.organization_id,
                        models_json=excluded.models_json,
                        metadata_json=excluded.metadata_json,
                        updated_at=excluded.updated_at""",
                    (
                        adapter_id,
                        model.name,
                        provider,
                        f"Local {provider.upper()} model {model.name} ({size_str})",
                        "active",
                        "__local_scan__",  # sentinel — 本地模型不需要真实 API key
                        ollama_base or "",
                        None,
                        None,
                        None,
                        models_json,
                        "{}",
                        "{}",
                        _json.dumps(metadata),
                        now, now,
                    ),
                )
            conn.commit()
            logging.getLogger(__name__).info(
                "Synced %d local models to adapter table", len(local_models))
        finally:
            conn.close()
        # Backfill discovered capability profiles for scanned locals
        try:
            from .capability_profile import ensure_capability_profiles_for_models

            ensure_capability_profiles_for_models(
                list(local_models or []), profile_data=None
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "ensure capability profiles after local sync skipped", exc_info=True
            )

    def _scan_local_models_sync(self):
        """Sync wrapper for _scan_local_models — runs in a dedicated event loop."""
        new_loop = asyncio.new_event_loop()
        try:
            new_loop.run_until_complete(
                asyncio.wait_for(self._scan_local_models(), timeout=10.0))
        finally:
            new_loop.close()
    
    # ===== 查询接口 =====
    
    def _refresh_adapter_models(self) -> None:
        """Re-read SQLite adapters into the in-memory registry.

        Management UI lists this process's ``_models``; core/onboarding can
        insert DeepSeek after infra boot. Without a refresh, /infra/models
        stays local-only until restart.
        """
        from .config_loader import _load_adapter_models

        try:
            fresh = _load_adapter_models()
        except Exception:
            logging.getLogger(__name__).debug(
                "adapter model refresh skipped", exc_info=True
            )
            return
        wanted = {m.id: m for m in fresh}
        stale = [
            mid
            for mid in list(self._models)
            if str(mid).startswith("adapter:") and mid not in wanted
        ]
        for mid in stale:
            self._models.pop(mid, None)
        for mid, model in wanted.items():
            cur = self._models.get(mid)
            if cur is None:
                self._models[mid] = model
                continue
            cur.config = model.config
            cur.provider = model.provider
            cur.enabled = model.enabled
            cur.status = model.status
            cur.display_name = model.display_name or cur.display_name

    async def list_models(
        self,
        source: Optional[str] = None,
        type: Optional[str] = None,
        enabled: Optional[bool] = None,
        status: Optional[str] = None
    ) -> List[ModelInfo]:
        """获取模型列表（首次调用自动扫描本地模型）。

        Args:
            source: source 参数。
            type: type 参数。
            enabled: 是否启用。
            status: status 参数。
        """
        if not self._local_scanned:
            self._local_scanned = True
            await self._scan_local_models()
        self._refresh_adapter_models()
        # 管理列表可见模型 → 无 YAML 精确种子时补 discovered 画像
        try:
            self.ensure_all_capability_profiles(force=False)
        except Exception:
            logging.getLogger(__name__).debug(
                "ensure_all_capability_profiles on list skipped", exc_info=True
            )
        models = list(self._models.values())
        
        # 过滤
        if source:
            models = [m for m in models if m.source.value == source]
        if type:
            models = [m for m in models if m.type.value == type]
        if enabled is not None:
            models = [m for m in models if m.enabled == enabled]
        if status:
            models = [m for m in models if m.status.value == status]
        
        # 按来源和名称排序
        def sort_key(m):
            source_order = {"config": 0, "external": 1, "local": 2}
            return (source_order.get(m.source.value, 3), m.name)
        
        models.sort(key=sort_key)
        return models
    
    async def get_model(self, model_id: str) -> Optional[ModelInfo]:
        """获取单个模型。

        Args:
            model_id: model 标识。
        """
        return self._models.get(model_id)

    def record_success(self, model_name: str):
        """Passive health: record a successful call. Resets failure TTL on success.

        Args:
            model_name: model_name 参数。
        """
        stats = self._recent_failures.setdefault(model_name, [])
        stats.append(True)
        if len(stats) > 20:
            stats.pop(0)
        self._first_failure_at.pop(model_name, None)  # reset TTL on success

    def record_failure(self, model_name: str):
        """Passive health: record a failed call. Sets first_failure_at on first failure.

        Args:
            model_name: model_name 参数。
        """
        import time
        stats = self._recent_failures.setdefault(model_name, [])
        stats.append(False)
        if len(stats) > 20:
            stats.pop(0)
        if model_name not in self._first_failure_at:
            self._first_failure_at[model_name] = time.time()

    def _failure_rate(self, model_name: str) -> float:
        """Return failure rate (0-1) from last 20 calls.
        
        Auto-recovery: if 5 minutes have passed since first failure, reset and return 0.
        """
        import time
        stats = self._recent_failures.get(model_name, [])
        if not stats:
            return 0.0
        # TTL auto-recovery
        first_at = self._first_failure_at.get(model_name)
        if first_at and time.time() - first_at > self._failure_ttl:
            self._recent_failures.pop(model_name, None)
            self._first_failure_at.pop(model_name, None)
            return 0.0
        return sum(1 for s in stats if not s) / len(stats)

    def _filter_health(self, model) -> bool:
        """健康过滤 + unavailable discard。本地模型文件不存在则直接丢弃。

        Uses passive ModelManager._failure_rate (no samples → 0.0 = healthy).
        On unexpected errors: fail-open so health filter cannot wipe the pool.
        """
        if _derive_model_state(model) == "unavailable":
            return False
        try:
            return self._failure_rate(model.name) <= 0.5
        except Exception:
            logging.getLogger(__name__).warning(
                "health filter failed open (keeping model)", exc_info=True
            )
            return True

    def get_default_model(self, purpose: str = "default") -> str:
        """Resolve purpose to model name via env vars (unique resolution point).

        Args:
            purpose: purpose 参数。
        """
        purpose_env_map = {
            "agent":       ("AIPLAT_AGENT_MODEL", "AIPLAT_DEFAULT_AGENT_MODEL"),
            "reasoning":   ("AIPLAT_AGENT_MODEL", "AIPLAT_DEFAULT_AGENT_MODEL"),
            "document":    ("AIPLAT_DOC_LLM_MODEL",),
            "code_gen":    ("AIPLAT_CODE_GEN_MODEL",),
            "code":        ("AIPLAT_CODE_GEN_MODEL",),
            "query_translation": ("AIPLAT_QUERY_MODEL",),
            "wiki_curation": ("AIPLAT_WIKI_CURATION_MODEL",),
            "ontology_gen": (),
            "reranker":    ("AIPLAT_RERANK_MODEL",),
            "eval_code":   ("AIPLAT_EVAL_MODEL",),
        }

        # P2-6: extend/override mapping from llm_profile.yaml env_model_map.
        try:
            import yaml as _yaml
            from pathlib import Path as _Path
            config_path = os.getenv("AIPLAT_LLM_CONFIG_PATH",
                str(_Path(__file__).resolve().parent.parent.parent.parent /
                    "config" / "infra" / "llm_profile.yaml"))
            _pdata = _yaml.safe_load(open(config_path)) or {}
            _env_map = _pdata.get("env_model_map", {})
            if isinstance(_env_map, dict):
                for _k, _v in _env_map.items():
                    if isinstance(_v, (list, tuple)) and _v:
                        purpose_env_map[str(_k)] = tuple(str(x) for x in _v)
                    elif isinstance(_v, str) and _v.strip():
                        purpose_env_map[str(_k)] = (_v.strip(),)
        except Exception:
            logging.getLogger(__name__).debug(
                "get_default_model: env_model_map unavailable, using built-in map",
                exc_info=True)

        resolved = ""
        if purpose in purpose_env_map:
            for env_name in purpose_env_map[purpose]:
                val = os.getenv(env_name, "").strip()
                if val:
                    resolved = val
                    break
        if not resolved:
            resolved = (os.getenv("AIPLAT_DEFAULT_CHAT_MODEL", "").strip()
                        or os.getenv("AIPLAT_LLM_MODEL", "").strip()
                        or os.getenv("AIPLAT_DEFAULT_MODEL", "").strip())
        if not resolved:
            return ""

        # P1-4: validate against registry — never return a model name that is
        # not registered (or disabled); the caller falls back to scoring.
        found = self._find_model_by_name(resolved)
        if found is None or not found.enabled:
            logging.getLogger("infra.model").warning(
                "get_default_model(%s): env model '%s' not in registry or disabled — ignoring",
                purpose, resolved)
            return ""
        return resolved

    def get_credentials(self, provider: str) -> dict:
        """Resolve API credentials for a provider via credential pool.

        Args:
            provider: provider 参数。
        """
        from infra.management.model.credential_pool import get_credential_pool
        try:
            pool = get_credential_pool(provider)
            key = pool.next()
            return {"api_key": key, "provider": provider}
        except RuntimeError:
            return {}

    def select_by_purpose(self, purpose: str, complexity: str = None) -> Optional[str]:
        """Select best model for purpose via capability scoring.

        Args:
            purpose: purpose 参数。
            complexity: complexity 参数。
        """
        candidates = self.select_by_purpose_list(purpose, complexity=complexity)
        return candidates[0] if candidates else None

    def select_by_purpose_list(self, purpose: str, complexity: str = None) -> List[str]:
        """Return all eligible models for purpose, scored and sorted (best first).

        Args:
            purpose: purpose 参数。
            complexity: complexity 参数。
        """
        try:
            import yaml
            from pathlib import Path
            config_path = os.getenv("AIPLAT_LLM_CONFIG_PATH",
                str(Path(__file__).resolve().parent.parent.parent.parent /
                    "config" / "infra" / "llm_profile.yaml"))
            profile_data = yaml.safe_load(open(config_path))
        except Exception:
            profile_data = {}

        profiles = profile_data.get("purpose_profiles", {})
        profile = profiles.get(purpose, {"prefer": ["chat"], "avoid": []})
        # P0-2/P1-3 fix: fallback must come from config and be validated against the
        # registry — the old `ultimate_model` key does not exist in llm_profile.yaml
        # and the hardcoded default "deepseek-chat" was returned without existence check.
        fallback_model = profile_data.get("fallback", {}).get("safe_model", "")

        # Read explicit model_overrides (preferred model, not hard override)
        overrides = profile_data.get("model_overrides", {})
        preferred = overrides.get(purpose) if purpose in overrides else None
        if preferred:
            # Verify model exists and is enabled
            found = False
            for m in self._models.values():
                if m.name == preferred and m.enabled:
                    found = True
                    break
            if not found:
                import logging as _logging
                _logging.getLogger("infra.model").warning(
                    f"Preferred model '{preferred}' for '{purpose}' not found or disabled"
                )
                preferred = None

        # Filter chat models
        chat_models = [m for m in self._models.values()
                       if hasattr(m, 'type') and m.type.value == "chat" and m.enabled]

        # Collect system resource data for resource-aware scoring
        available_ram_bytes = 0
        if _psutil_available:
            try:
                available_ram_bytes = psutil.virtual_memory().available
            except Exception:  # noqa: ram-check-fallback
                pass

        scored = []
        res = collect_platform_resources()
        best_api_model = None
        for m in chat_models:
            caps = set(m.capabilities or ["chat"]) | set(m.tags or [])
            # Inherit provider-level capabilities (e.g., 'reasoning' from DeepSeek provider)
            provider_caps = _PROVIDER_CAPABILITIES.get(m.provider, set())
            caps |= provider_caps
            if not any(c in caps for c in profile.get("prefer", ["chat"])):
                continue
            if any(c in caps for c in profile.get("avoid", [])):
                continue
            # Hard require: model MUST have these capabilities (check merged caps including provider)
            require = profile.get("require", {}).get("capabilities", [])
            if require and not all(c in caps for c in require):
                continue

            # Phase 12.1: complexity-based filtering via capability_profile.routing_rules
            if complexity:
                model_caps = _capability_profile_for(m.name, profile_data)
                routing_rules = model_caps.get("routing_rules", {}) or {}
                min_c = routing_rules.get("min_complexity", 0)
                max_c = routing_rules.get("max_complexity", 5)
                c_map = {"simple": 1, "medium": 2, "complex": 4}
                c_num = c_map.get(complexity, 2)
                if c_num < min_c or c_num > max_c:
                    continue  # model doesn't match this complexity tier

            # Inject strength tags from capability_profile SSOT into scoring caps
            prof_model_caps = _capability_profile_for(m.name, profile_data)
            if prof_model_caps.get("reasoning_quality", 0) >= 3:
                caps.add("reasoning")
            if "code_generation" in (prof_model_caps.get("strength_areas") or []):
                caps.add("code")

            # ── Resource-aware hard block: models larger than free RAM cannot load ──
            # (soft resource pressure is scored inside _score_model #1; keep the
            #  hard block here so oversized models never enter the candidate list)
            _provider = getattr(m, 'provider', '')
            if available_ram_bytes > 0 and hasattr(m, 'size') and m.size and _provider not in ("ollama", "openai", "deepseek", "anthropic", "openrouter"):
                if m.size / available_ram_bytes > 1.0:
                    continue  # hard block: model larger than free RAM — cannot load

            # ── Unified v3 scoring (P1-5 双轨收敛) ──
            # Same _score_model as unified_pipeline; no separate v2 scoring logic.
            # Pre-compute best API model once for quality-gated local preference (#15).
            if best_api_model is None:
                api_candidates = [cand for cand in chat_models
                                  if getattr(getattr(cand, 'source', None), 'value', '') == "external"]
                if api_candidates:
                    api_scored = [(_score_model(cand, purpose, profile, res, {}, profile_data, None), cand)
                                  for cand in api_candidates]
                    api_scored.sort(key=lambda x: x[0], reverse=True)
                    best_api_model = api_scored[0][1]

            score = _score_model(m, purpose, profile, res, {}, profile_data, best_api_model)
            scored.append((score, m.name))

        if not scored:
            # P0-2 fix: fallback must exist in the registry — never return a
            # model name that is not registered (old code returned the hardcoded
            # 'deepseek-chat' even when the registry was empty).
            if fallback_model and self._find_model_by_name(fallback_model):
                return [fallback_model]
            import logging as _fb_logging
            _fb_logging.getLogger("infra.model").warning(
                f"No eligible model for purpose='{purpose}'; "
                f"fallback_model='{fallback_model}' missing or not in registry")
            return []

        scored.sort(key=lambda x: (x[0], x[1] == fallback_model), reverse=True)
        result = [name for score, name in scored]

        # ── Passive health filter: skip models with >50% recent failure rate ──
        healthy = [name for name in result if self._failure_rate(name) <= 0.5]
        result = healthy if healthy else result  # keep at least 1

        # ── Preferred model (model_overrides) → move to head ──
        if preferred and preferred in result:
            result.remove(preferred)
            result.insert(0, preferred)
        elif preferred and preferred not in result:
            import logging
            logging.getLogger("infra.model").warning(
                f"Preferred model '{preferred}' for '{purpose}' not in scored list "
                f"(may have wrong capabilities or is disabled). Falling back to auto-selection."
            )

        return result

    # ═══ 统一评分管道 v2.1 ═══

    def _find_model_by_name(self, name: str) -> Optional[ModelInfo]:
        """按名称查找模型。"""
        for m in self._models.values():
            if m.name == name:
                return m
        return None

    def unified_pipeline(
        self, purpose: str, messages: list | None,
        preferences: dict, profile_data: dict,
    ) -> str:
        """统一评分管道。env var 和 model_overrides 作为偏好参数，不再硬覆盖。

        Args:
            purpose: purpose 参数。
            messages: messages 参数。
            preferences: preferences 参数。
            profile_data: profile_data 参数。
        """
        import time as _time
        res = collect_platform_resources()

        safe = profile_data.get("fallback", {})
        safe_model = safe.get("safe_model", "qwen2.5:3b")
        safe_model_alt = safe.get("safe_model_alt", "qwen2.5-coder:7b")
        safe_ram_limit_gb = safe.get("safe_model_ram_limit", 4)

        profile = profile_data.get("purpose_profiles", {}).get(purpose, {})
        profile = dict(profile) if isinstance(profile, dict) else {}
        # Upgrade path: raise the reasoning floor and refuse weaker fallbacks.
        strict = bool((preferences or {}).get("capability_strict"))
        floor = (preferences or {}).get("reasoning_floor")
        if floor is not None:
            try:
                floor_n = int(floor)
            except (TypeError, ValueError):
                floor_n = 0
            if floor_n > 0:
                req = dict(profile.get("require") or {})
                req["reasoning_quality"] = max(int(req.get("reasoning_quality") or 0), floor_n)
                profile["require"] = req

        models = [m for m in self._models.values()
                  if hasattr(m, 'type') and m.type.value == "chat"]

        # 为什么：敏感/离线 local_only 必须在评分前剔除云端候选，禁止外发选模
        local_only = bool((preferences or {}).get("local_only"))
        if local_only:
            models = [m for m in models if _is_local_model(m)]

        # ── 降级链路（硬约束不变，逐级放宽软约束） ──
        soft_filters = [
            ("full",     lambda m: (_filter_capability(m, purpose, profile, profile_data)
                                    and self._filter_health(m)
                                    and _filter_latency(m))),
            ("-cap",     lambda m: (self._filter_health(m)
                                    and _filter_latency(m))),
            ("-cap-hlt", lambda m: _filter_latency(m)),
            ("none",     lambda m: True),
        ]

        for level_name, soft_fn in soft_filters:
            if strict and level_name != "full":
                break
            # 为什么：local_only 禁止软降级到 none 级别重新纳入云端模型
            if local_only and level_name == "none":
                break
            passed = [m for m in models
                       if _hard_filter(m, res, profile_data)[0] and soft_fn(m)]
            if passed:
                if level_name != "full":
                    # P2-8: degraded levels (-cap-hlt / none) drop the health filter —
                    # log which candidates are health-poor so the relaxation is observable.
                    _health_bad = [
                        m.name for m in passed if not self._filter_health(m)
                    ]
                    logging.getLogger(__name__).warning(
                        "Model selection degraded to level=%s for purpose=%s; "
                        "candidates with poor health (failure_rate>50%%): %s",
                        level_name, purpose, _health_bad or "none")

                # Sole survivor: explain near-misses (e.g. code_gen on 16GB Mac
                # only keeps qwen2.5-coder:7b — 14b RAM-gated, 3b rq-gated, no API).
                if level_name == "full" and len(passed) == 1:
                    _near: list[str] = []
                    for _m in models:
                        if _m.name == passed[0].name:
                            continue
                        _ok, _why = _hard_filter(_m, res, profile_data)
                        if not _ok:
                            _near.append(f"{_m.name}:hard:{_why}")
                            continue
                        if not _filter_capability(_m, purpose, profile, profile_data):
                            _near.append(f"{_m.name}:cap_fail")
                            continue
                        if not self._filter_health(_m):
                            _near.append(f"{_m.name}:health_fail")
                            continue
                        if not _filter_latency(_m):
                            _near.append(f"{_m.name}:latency_fail")
                    logging.getLogger(__name__).info(
                        "Model selection sole candidate for purpose=%s: %s; "
                        "near_misses=%s",
                        purpose,
                        passed[0].name,
                        _near[:12] or "none",
                    )

                # Pre-compute best API model for quality-gated comparison (#15)
                best_api_model = None
                api_candidates = [m for m in passed
                                  if getattr(getattr(m, 'source', None), 'value', '') == "external"]
                if api_candidates:
                    # Use full scoring (without local preference) to find best API model
                    api_scored = [(_score_model(m, purpose, profile, res, preferences, profile_data,
                                               best_api_model=None), m)
                                  for m in api_candidates]
                    api_scored.sort(key=lambda x: x[0], reverse=True)
                    best_api_model = api_scored[0][1]

                scored = [(_score_model(m, purpose, profile, res, preferences, profile_data,
                                        best_api_model=best_api_model), m)
                          for m in passed]
                scored.sort(key=lambda x: x[0], reverse=True)

                # P2 exploration: optional epsilon-greedy (default 0.0 = stable-first,
                # unchanged behaviour). With explore_epsilon > 0, pick a non-top
                # candidate with that probability so new/cold models get sampled.
                _expl_cfg = (profile_data or {}).get("model_exploration", {}) or {}
                _eps = float(_expl_cfg.get("explore_epsilon", 0.0))
                if _eps > 0.0 and len(scored) > 1 and random.random() < _eps:
                    _pick = scored[random.randint(1, len(scored) - 1)]
                    logging.getLogger(__name__).info(
                        "Model exploration: epsilon=%.2f picked '%s' (score %.1f) over top '%s' (%.1f)",
                        _eps, _pick[1].name, _pick[0], scored[0][1].name, scored[0][0])
                    return _pick[1].name

                return scored[0][1].name

        # Upgrade attempts must not fall through to a weaker safe model.
        if strict:
            return ""

        # ── Safe Model 保底：优先 API，再本地安全模型 ──
        # 为什么：local_only 时 safe_model 也不得回落到云端
        for safe_name in [safe_model_alt, safe_model]:
            safe_m = self._find_model_by_name(safe_name)
            if safe_m is None:
                continue
            # 为什么：local_only 时跳过非本地 safe_model，防止云端兜底绕过
            if local_only and not _is_local_model(safe_m):
                continue
            ok, _reason = _hard_filter(safe_m, res, profile_data)
            if not ok:
                continue
            if safe_m.size and safe_m.size > 0:
                if res.ram_bytes < safe_ram_limit_gb * 1024**3:
                    logging.getLogger(__name__).warning(
                        "Safe model %s needs >=%.0fGB but only %.1fGB available",
                        safe_name, safe_ram_limit_gb, res.ram_bytes / 1e9)
                    continue
            logging.getLogger(__name__).warning("All models filtered, falling back to safe_model=%s", safe_name)
            return safe_name

        # 为什么：local_only 无本地候选时必须硬失败，禁止静默云端兜底
        if local_only:
            raise RuntimeError(
                "local_only=True but no local model passed filters "
                f"(including safe models {safe_model}, {safe_model_alt}). "
                "Refusing cloud fallback."
            )
        raise RuntimeError(
            f"No model can run on this hardware. "
            f"RAM={res.ram_bytes/1e9:.1f}GB, VRAM={res.vram_bytes/1e9:.1f}GB, "
            f"GPU={res.gpu_vendor}. "
            f"Safe models ({safe_model}, {safe_model_alt}) also cannot load."
        )

    def get_model_tier(self, model_name: str, profile_data: dict = None) -> str:
        """Determine tier from model capabilities (single source of truth).

        Args:
            model_name: model_name 参数。
            profile_data: profile_data 参数。
        """
        if profile_data is None:
            try:
                from pathlib import Path
                import yaml as _yaml
                config_path = os.getenv("AIPLAT_LLM_CONFIG_PATH",
                    str(Path(__file__).resolve().parent.parent.parent.parent /
                        "config" / "infra" / "llm_profile.yaml"))
                with open(config_path) as f:
                    profile_data = _yaml.safe_load(f) or {}
            except Exception:
                return "unknown"

        tiers = profile_data.get("tiers", {})
        cap = _capability_profile_for(model_name, profile_data)

        if isinstance(cap, dict) and cap:
            reasoning = cap.get("reasoning_quality", 1)
            semantic = cap.get("semantic_understanding", 1)
            complexity = min(max(reasoning * 0.6 + semantic * 0.4, 0.5), 4.99)
        else:
            complexity = 2.5

        for tier_name, tier_config in sorted(tiers.items()):
            if not isinstance(tier_config, dict):
                continue
            rng = tier_config.get("complexity_range", [0, 0])
            if len(rng) >= 2 and rng[0] <= complexity < rng[1]:
                return tier_name

        return "unknown"

    def select(self, model_name: str = "", purpose: str = "") -> Optional[ModelInfo]:
        """Select model by name or purpose. Returns full ModelInfo with provider/base_url/api_key_env.

        Args:
            model_name: model_name 参数。
            purpose: purpose 参数。
        """
        name = model_name.strip() if model_name else ""
        if not name and purpose:
            name = self.get_default_model(purpose)
        if not name:
            name = self.get_default_model("default")
        if not name:
            return None
        # Search by name first (user-friendly), then by ID.
        # P2-7 fix: prefer LOCAL over EXTERNAL only when quality-gated — the old
        # unconditional local-first could pick a much worse model when both a
        # local and an API model share the same name. Reuses _within_quality_band
        # (same gate as unified_pipeline #15).
        best = None
        local_match = None
        for m in self._models.values():
            if m.name == name:
                if m.source == ModelSource.LOCAL:
                    local_match = m
                elif best is None:
                    best = m
        if local_match is not None:
            if best is None:
                return local_match  # pure local env — no API counterpart
            try:
                import yaml as _yaml
                from pathlib import Path as _Path
                _config_path = os.getenv("AIPLAT_LLM_CONFIG_PATH",
                    str(_Path(__file__).resolve().parent.parent.parent.parent /
                        "config" / "infra" / "llm_profile.yaml"))
                _pdata = _yaml.safe_load(open(_config_path)) or {}
            except Exception:
                _pdata = {}
            if _has_sufficient_data(local_match, min_successes=5) and \
                    _within_quality_band(local_match, best, _pdata):
                return local_match
            logging.getLogger("infra.model").info(
                "select(%s): local model '%s' not within quality band of API '%s' — using API",
                name, local_match.name, best.name)
            return best
        if best is not None:
            return best
        return self._models.get(name)

    # ===== 管理接口 =====
    
    def _generate_model_id(self, name: str, provider: str) -> str:
        """生成模型 ID"""
        import re
        safe_name = re.sub(r'[^a-zA-Z0-9_-]', '-', name.lower())
        safe_provider = re.sub(r'[^a-zA-Z0-9_-]', '-', provider.lower())
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
        return f"{safe_provider}:{safe_name}-{timestamp}"
    
    async def add_model(self, model: ModelInfo) -> ModelInfo:
        """添加模型（仅支持 external 来源）。

        Args:
            model: 模型名。
        """
        if model.source != ModelSource.EXTERNAL:
            raise ValueError("Only external models can be added")
        
        # 生成 ID
        if not model.id:
            model.id = self._generate_model_id(model.name, model.provider)
        
        model.created_at = datetime.now(timezone.utc)
        model.updated_at = datetime.now(timezone.utc)
        
        self._models[model.id] = model
        self._storage.save(list(self._models.values()))
        # Management UI add → capability profile SSOT（YAML 精确种子跳过；否则 discovered）
        try:
            from .capability_profile import ensure_capability_profile

            ensure_capability_profile(
                model.name,
                provider=str(model.provider or ""),
                model_type=str(
                    getattr(model.type, "value", model.type) if model.type else "chat"
                ),
                size=int(model.size or 0),
                capabilities=list(model.capabilities or []),
                profile_data=None,  # 自动加载 llm_profile，避免误写 YAML 种子模型
            )
        except Exception:
            logging.getLogger(__name__).debug(
                "ensure_capability_profile on add_model skipped", exc_info=True
            )
        
        return model

    def ensure_all_capability_profiles(self, *, force: bool = False) -> Dict[str, Any]:
        """为当前注册表中启用的模型补齐能力画像（YAML 精确种子跳过）。

        Args:
            force: True 时重写 discovered 层。
        """
        try:
            from .capability_profile import ensure_capability_profiles_for_models

            profile_data: Dict[str, Any] = {}
            try:
                import yaml as _yaml
                from pathlib import Path as _Path

                cfg = os.getenv(
                    "AIPLAT_LLM_CONFIG_PATH",
                    str(
                        _Path(__file__).resolve().parent.parent.parent.parent
                        / "config"
                        / "infra"
                        / "llm_profile.yaml"
                    ),
                )
                with open(cfg, encoding="utf-8") as f:
                    profile_data = _yaml.safe_load(f) or {}
            except Exception:
                logging.getLogger(__name__).debug(
                    "load llm_profile for ensure skipped", exc_info=True
                )

            models = [m for m in self._models.values() if getattr(m, "enabled", True)]
            return ensure_capability_profiles_for_models(
                models, profile_data=profile_data, force=force
            )
        except Exception as e:
            logging.getLogger(__name__).warning(
                "ensure_all_capability_profiles failed: %s", e, exc_info=True
            )
            return {"ensured": 0, "skipped": 0, "names": [], "error": str(e)}
    
    async def update_model(self, model_id: str, updates: Dict[str, Any]) -> Optional[ModelInfo]:
        """更新模型配置。

        Args:
            model_id: model 标识。
            updates: updates 参数。
        """
        model = self._models.get(model_id)
        if not model:
            return None
        
        if model.source == ModelSource.CONFIG:
            # Config models: allow updating apiKeyEnv (env var name) and writing the key to .env.local
            cfg_updates = updates.get("config") if isinstance(updates.get("config"), dict) else {}
            api_key_val = cfg_updates.get("apiKey") or cfg_updates.get("api_key") or ""
            api_key_env = cfg_updates.get("apiKeyEnv") or cfg_updates.get("api_key_env") or ""
            if api_key_val and api_key_env:
                _write_env_local(api_key_env, api_key_val)
                os.environ[api_key_env] = api_key_val
                model.config.api_key_env = api_key_env
                model.updated_at = datetime.now(timezone.utc)
                return model
            if api_key_env and api_key_env != model.config.api_key_env:
                model.config.api_key_env = api_key_env
                model.updated_at = datetime.now(timezone.utc)
                return model
            raise ValueError("Config models: please provide apiKey + apiKeyEnv to update the key, or apiKeyEnv alone to change the env var name")
        
        # 更新字段
        for key, value in updates.items():
            if key == "config" and isinstance(value, dict):
                for cfg_key, cfg_value in value.items():
                    # Map camelCase frontend keys to snake_case model fields
                    mapped = {"adapterId": "adapter_id", "apiKeyEnv": "api_key_env",
                              "maxTokens": "max_tokens", "topP": "top_p",
                              "baseUrl": "base_url", "apiKey": "api_key"}.get(cfg_key, cfg_key)
                    if hasattr(model.config, mapped):
                        setattr(model.config, mapped, cfg_value)
            elif hasattr(model, key):
                setattr(model, key, value)
        
        model.updated_at = datetime.now(timezone.utc)
        
        if model.source in (ModelSource.EXTERNAL, ModelSource.CONFIG):
            self._storage.save(list(self._models.values()))
        
        return model
    
    async def delete_model(self, model_id: str) -> bool:
        """删除模型（仅支持 external 来源）。

        Args:
            model_id: model 标识。
        """
        model = self._models.get(model_id)
        if not model:
            return False
        
        if model.source != ModelSource.EXTERNAL:
            raise ValueError("Only external models can be deleted")
        
        del self._models[model_id]
        self._storage.save(list(self._models.values()))
        
        return True
    
    async def enable_model(self, model_id: str) -> Optional[ModelInfo]:
        """启用模型。

        Args:
            model_id: model 标识。
        """
        return await self.update_model(model_id, {"enabled": True})
    
    async def disable_model(self, model_id: str) -> Optional[ModelInfo]:
        """禁用模型。

        Args:
            model_id: model 标识。
        """
        return await self.update_model(model_id, {"enabled": False})
    
    # ===== 测试接口 =====
    
    async def test_connectivity(self, model_id: str) -> Dict[str, Any]:
        """测试模型连通性。

        Args:
            model_id: model 标识。
        """
        model = self._models.get(model_id)
        if not model:
            return {"success": False, "error": "Model not found"}
        
        result = await self._health_checker.check_connectivity(model)
        
        # 更新模型状态
        if result.get("success"):
            model.status = ModelStatus.AVAILABLE
        else:
            model.status = ModelStatus.UNAVAILABLE
        
        model.updated_at = datetime.now(timezone.utc)
        
        return result
    
    async def test_response(self, model_id: str) -> Dict[str, Any]:
        """测试模型响应。

        Args:
            model_id: model 标识。
        """
        model = self._models.get(model_id)
        if not model:
            return {"success": False, "error": "Model not found"}
        
        result = await self._health_checker.check_response(model)
        
        # 更新模型状态和统计
        if result.get("success"):
            model.status = ModelStatus.AVAILABLE
            model.stats.requests_total += 1
            model.stats.requests_success += 1
            model.stats.tokens_total += result.get("tokens_used", 0)
            model.stats.last_request_at = datetime.now(timezone.utc)
        else:
            model.status = ModelStatus.ERROR if "error" in result else ModelStatus.UNAVAILABLE
            model.stats.requests_total += 1
            model.stats.requests_failed += 1
        
        model.updated_at = datetime.now(timezone.utc)
        
        return result
    
    # ===== 扫描接口 =====
    
    async def scan_local_models(self, endpoint: str = None) -> List[ModelInfo]:
        """重新扫描本地模型（管理 UI 调用）。去重后返回，避免重复显示。

        Args:
            endpoint: endpoint 参数。
        """
        if endpoint:
            endpoints = [endpoint]
        else:
            endpoints = self._config_loader.get_local_scan_endpoints()
        if not endpoints:
            return []

        before = {m.name for m in self._models.values()}

        local_models = await scan_local_models(endpoints)

        for model in local_models:
            existing = self._find_model_by_name(model.name)
            if existing is not None:
                if not existing.size or existing.size == 0:
                    existing.size = getattr(model, 'size', None) or existing.size
                if getattr(model, 'quantization', None):
                    existing.quantization = model.quantization
                existing.is_downloaded = True
                existing.supports_gpu = True
                # 修正适配器注册时的类型/provider 误判
                if model.provider and existing.provider in ("deepseek", "openai", "anthropic"):
                    existing.provider = model.provider
                if model.type and model.type != existing.type:
                    existing.type = model.type
                continue
            if model.id not in self._models:
                self._models[model.id] = model

        try:
            await self._sync_local_to_adapter(local_models, endpoints)
        except Exception as e:
            logging.debug("scan→adapter sync skipped: %s", str(e)[:200], exc_info=True)

        after = {m.name for m in self._models.values()}
        self._scan_new_count = len(after - before)

        return local_models
    
    async def get_providers(self) -> List[Dict[str, Any]]:
        """获取支持的 Provider 列表。

        P2-A3: provider 元数据配置化（config/providers.yaml），新增
        provider = 改配置零代码。硬编码列表保留为 fallback（YAML 缺失时）。
        """
        try:
            import yaml as _yaml
            from pathlib import Path as _P
            cfg_path = _P(__file__).resolve().parents[3] / "config" / "providers.yaml"
            if cfg_path.exists():
                data = _yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
                out = []
                for p in data.get("providers", []):
                    if not isinstance(p, dict) or not p.get("enabled", True):
                        continue
                    out.append({
                        "id": p.get("id", ""),
                        "name": p.get("name", p.get("id", "")),
                        "type": p.get("type", "external"),
                        "requires_api_key": bool(p.get("requires_api_key", True)),
                        "capabilities": list(p.get("capabilities") or []),
                        "env_key": p.get("env_key", ""),
                        "base_url_env": p.get("base_url_env", ""),
                    })
                if out:
                    # Always expose the local embedding provider (not config-driven)
                    out.append({
                        "id": "local-embedding",
                        "name": "Local Embedding (HuggingFace)",
                        "type": "local",
                        "requires_api_key": False,
                        "capabilities": ["embedding"],
                    })
                    return out
        except Exception as e:  # noqa: BLE001
            import logging as _lg
            _lg.getLogger(__name__).debug("providers.yaml load failed: %s", e)
        return [
            {
                "id": "deepseek",
                "name": "DeepSeek",
                "type": "external",
                "requires_api_key": True,
                "capabilities": ["chat", "reasoning"]
            },
            {
                "id": "openai",
                "name": "OpenAI",
                "type": "external",
                "requires_api_key": True,
                "capabilities": ["chat", "embedding", "image", "audio"]
            },
            {
                "id": "anthropic",
                "name": "Anthropic",
                "type": "external",
                "requires_api_key": True,
                "capabilities": ["chat"]
            },
            {
                "id": "ollama",
                "name": "Ollama",
                "type": "local",
                "requires_api_key": False,
                "capabilities": ["chat", "embedding"]
            },
            {
                "id": "local-embedding",
                "name": "Local Embedding (HuggingFace)",
                "type": "local",
                "requires_api_key": False,
                "capabilities": ["embedding"]
            },
            {
                "id": "custom",
                "name": "Custom/OpenAI-Compatible",
                "type": "external",
                "requires_api_key": True,
                "capabilities": ["chat", "embedding"]
            }
        ]
    
    # ===== 引擎注册接口 =====
    
    def register_provider(self, name: str, provider: Any):
        """注册 Provider 实例。

        Args:
            name: name 参数。
            provider: provider 参数。
        """
        self._providers[name] = provider
    
    def get_provider(self, model_id: str) -> Optional[Any]:
        """获取模型的 Provider。

        Args:
            model_id: model 标识。
        """
        model = self._models.get(model_id)
        if not model:
            return None
        return self._providers.get(model.provider)

    def retire_stale_models(self, inactivity_days: int = 30) -> int:
        """Phase 51: Auto-retire models unused for N days.

        Args:
            inactivity_days: inactivity_days 参数。
        """
        cutoff = datetime.now(timezone.utc).timestamp() - (inactivity_days * 86400)
        retired = 0
        for model in list(self._models.values()):
            if model.source == ModelSource.CONFIG:
                continue  # config models never auto-retire
            if model.status == ModelStatus.AVAILABLE:
                created = getattr(model, 'created_at', None)
                if isinstance(created, (int, float)):
                    created = datetime.fromtimestamp(created, tz=timezone.utc).timestamp()
                elif isinstance(created, datetime):
                    created = created.timestamp()
                else:
                    continue
                if created < cutoff:
                    model.status = ModelStatus.DEPRECATED
                    model.metadata["retired_reason"] = f"inactive {inactivity_days}+ days"
                    retired += 1
        if retired:
            logging.getLogger("infra.model").info(
                "Auto-retired %d stale models (inactive ≥%d days)", retired, inactivity_days
            )
        return retired

    async def get_status(self) -> Status:
        """获取状态"""
        available_count = sum(1 for m in self._models.values() if m.status == ModelStatus.AVAILABLE)
        total_count = len(self._models)
        
        if total_count == 0:
            return Status.UNKNOWN
        elif available_count == total_count:
            return Status.HEALTHY
        elif available_count > 0:
            return Status.DEGRADED
        else:
            return Status.UNHEALTHY
    
    async def health_check(self) -> HealthStatus:
        """健康检查"""
        issues = []
        for model in self._models.values():
            if model.enabled and model.status in [ModelStatus.UNAVAILABLE, ModelStatus.ERROR]:
                issues.append(f"Model {model.name} is {model.status.value}")
        
        status = Status.HEALTHY if not issues else Status.UNHEALTHY
        return HealthStatus(
            status=status,
            message=f"Models: {len(self._models)} total, {sum(1 for m in self._models.values() if m.enabled)} enabled",
            details={
                "total_models": len(self._models),
                "available_models": sum(1 for m in self._models.values() if m.status == ModelStatus.AVAILABLE),
                "enabled_models": sum(1 for m in self._models.values() if m.enabled),
                "unhealthy": issues
            }
        )

    def export_models(self, output_dir: str, progress_cb=None) -> dict:
        """Export model manifest for offline deployment (FDE Toolkit A).
        
        Generates a models_manifest.json listing all models (name, provider, source).
        Does NOT export model files (GGUF) — ollama models are re-pulled at customer site.
        Remote API models export as metadata only (FDE configures API keys at customer site).
        
        Args:
            output_dir: Target directory for manifest
            progress_cb: Optional callback(i, total, model_name) for progress tracking
        """
        manifests = {"local": [], "remote": [], "skipped": []}
        os.makedirs(output_dir, exist_ok=True)
        models = list(self._models.values())
        total = len(models)
        for i, model in enumerate(models):
            if progress_cb:
                progress_cb(i, total, model.name)
            entry = {"name": model.name, "provider": model.provider,
                     "source": model.source.value if hasattr(model.source, 'value') else str(model.source)}
            if model.provider == "ollama" and model.source in (ModelSource.LOCAL, "local"):
                manifests["local"].append(entry)
            elif model.provider in ("openai", "deepseek", "anthropic"):
                manifests["remote"].append(entry)
            else:
                manifests["skipped"].append(entry)
        # Write manifest
        import json as _json
        manifest_path = os.path.join(output_dir, "models_manifest.json")
        with open(manifest_path, "w") as fh:
            _json.dump(manifests, fh, indent=2, ensure_ascii=False)
        return manifests
