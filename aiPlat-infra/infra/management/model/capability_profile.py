"""Model capability profile SSOT — merge seed + evidence + human_review.

职责
----
选模用的富能力画像（reasoning_quality / weakness_areas 等）统一经本模块解析。
落盘在 adapters.metadata_json.capability_profile；YAML model_capabilities 仅作种子。

非目标
------
- 不替代粗标签 capabilities_json（chat/reasoning）
- 不接 Eval Case Bank 宣称回写
- 不按 agent_id / 业务角色分支
"""

from __future__ import annotations

import json
import logging
import sqlite3
import time
from typing import Any, Dict, List, Mapping, MutableMapping, Optional

_log = logging.getLogger(__name__)

SOURCE_EVIDENCE = "evidence"
SOURCE_HUMAN = "human_review"
SOURCE_DISCOVERED = "discovered"
_VALID_SOURCES = frozenset({SOURCE_EVIDENCE, SOURCE_HUMAN, SOURCE_DISCOVERED})

# 空画像时的安全默认（未登记模型）
_EMPTY_DEFAULTS: Dict[str, Any] = {
    "reasoning_quality": 1,
    "context_window": 4096,
    "hallucination_rate": 0.10,
    "semantic_understanding": 1,
    "strength_areas": [],
    "weakness_areas": [],
    "routing_rules": {},
}

_LIST_UNION_KEYS = frozenset({"weakness_areas", "strength_areas"})


def _profiles_store_path() -> str:
    """无 adapter 行时的能力画像旁路落盘路径。"""
    import os

    override = (os.getenv("AIPLAT_MODEL_CAPABILITY_STORE") or "").strip()
    if override:
        return override
    return os.path.expanduser("~/.aiplat/model_capability_profiles.json")


def _load_profiles_store() -> Dict[str, Any]:
    import os

    path = _profiles_store_path()
    if not path or not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
        return raw if isinstance(raw, dict) else {}
    except Exception:
        _log.debug("load profiles store failed", exc_info=True)
        return {}


def _save_profiles_store(store: Mapping[str, Any]) -> bool:
    import os

    path = _profiles_store_path()
    if not path:
        return False
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(store), f, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
        return True
    except Exception:
        _log.warning("save profiles store failed path=%s", path, exc_info=True)
        return False


def _has_yaml_named_seed(model_name: str, profile_data: Optional[Mapping[str, Any]]) -> bool:
    """是否在 YAML model_capabilities 中有精确名条目（不含模糊匹配）。"""
    caps = _as_dict((profile_data or {}).get("model_capabilities"))
    name = str(model_name or "").strip()
    return bool(name and isinstance(caps.get(name), Mapping))


def _load_llm_profile_data() -> Dict[str, Any]:
    """加载 llm_profile.yaml（失败返回空 dict）。"""
    import os
    from pathlib import Path

    cfg = (os.getenv("AIPLAT_LLM_CONFIG_PATH") or "").strip()
    if not cfg:
        cfg = str(
            Path(__file__).resolve().parent.parent.parent.parent
            / "config"
            / "infra"
            / "llm_profile.yaml"
        )
    try:
        import yaml

        with open(cfg, encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
        return raw if isinstance(raw, dict) else {}
    except Exception:
        _log.debug("load llm_profile failed path=%s", cfg, exc_info=True)
        return {}


def infer_capability_seed(
    model_name: str,
    *,
    provider: str = "",
    model_type: str = "chat",
    size: int = 0,
    capabilities: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """按名称/体积/类型启发式推断发现种子（不点名锁业务角色）。

    Args:
        model_name: 模型名。
        provider: 提供方（ollama/deepseek/…）。
        model_type: chat/embedding/…。
        size: 本地体积 bytes；0 表示未知/API。
        capabilities: 粗标签列表。

    Returns:
        可写入 ``discovered`` 层的能力字段 dict。
    """
    name = str(model_name or "").strip()
    low = name.lower()
    prov = str(provider or "").strip().lower()
    mtype = str(model_type or "chat").strip().lower()
    caps_in = {str(c).lower() for c in (capabilities or [])}

    seed: Dict[str, Any] = {
        "reasoning_quality": 2,
        "semantic_understanding": 3,
        "context_window": 32768,
        "hallucination_rate": 0.08,
        "strength_areas": [],
        "weakness_areas": [],
        "routing_rules": {"min_complexity": 0, "max_complexity": 3},
        "_inferred": True,
    }

    # Non-chat modalities: keep out of code/reasoning competition
    if mtype in ("embedding", "rerank", "reranker", "ocr", "audio", "image", "tts"):
        seed.update(
            {
                "reasoning_quality": 1,
                "semantic_understanding": 2,
                "strength_areas": [mtype if mtype != "reranker" else "rerank"],
                "weakness_areas": [
                    "reasoning",
                    "code_generation",
                    "structured_file_output",
                    "long_form_summary",
                    "instruction_following",
                ],
                "routing_rules": {"min_complexity": 0, "max_complexity": 1},
            }
        )
        return seed
    if any(k in low for k in ("embed", "rerank", "whisper", "tts", "ocr", "tesseract")):
        seed.update(
            {
                "reasoning_quality": 1,
                "strength_areas": ["embedding"] if "embed" in low else ["utility"],
                "weakness_areas": [
                    "reasoning",
                    "code_generation",
                    "structured_file_output",
                    "long_form_summary",
                ],
                "routing_rules": {"min_complexity": 0, "max_complexity": 1},
            }
        )
        return seed

    size_gb = (int(size or 0) / (1024**3)) if size else 0.0
    is_local = prov in ("ollama", "lmstudio", "omlx", "vllm", "local") or size_gb > 0

    # Size → reasoning floor
    if size_gb >= 20 or any(t in low for t in (":32b", "32b", "27b", "70b", "72b")):
        seed["reasoning_quality"] = 4
        seed["semantic_understanding"] = 4
        seed["routing_rules"] = {"min_complexity": 1, "max_complexity": 4}
    elif size_gb >= 10 or any(t in low for t in (":14b", "14b", ":12b", "12b", ":13b")):
        seed["reasoning_quality"] = 3
        seed["semantic_understanding"] = 4
        seed["routing_rules"] = {"min_complexity": 1, "max_complexity": 3}
    elif size_gb >= 5 or any(t in low for t in (":7b", "7b", ":8b", "8b", ":9b", "9b")):
        seed["reasoning_quality"] = 3
        seed["semantic_understanding"] = 3
        seed["routing_rules"] = {"min_complexity": 0, "max_complexity": 3}
    elif size_gb > 0 or any(t in low for t in (":3b", "3b", ":1.5b", "1b", "0.5b")):
        seed["reasoning_quality"] = 1
        seed["semantic_understanding"] = 2
        seed["routing_rules"] = {"min_complexity": 0, "max_complexity": 2}

    strengths: List[str] = ["chat"]
    weaknesses: List[str] = []

    if any(k in low for k in ("coder", "code", "codex")) or "code" in caps_in:
        strengths.extend(["code_generation", "fact_lookup"])
        seed["reasoning_quality"] = max(int(seed["reasoning_quality"]), 3)
    # 仅名称像 reasoner 才标 structured 弱点；provider 粗标签 reasoning≠易空 content
    is_reasoner_name = any(
        k in low for k in ("reasoner", "-r1", ":r1", "thinking", "deepseek-r1")
    )
    if is_reasoner_name:
        strengths.append("reasoning")
        seed["reasoning_quality"] = max(int(seed["reasoning_quality"]), 4)
        # Historical: reasoning channels can starve content on structured codegen
        weaknesses.extend(["structured_file_output", "code_generation"])
    elif "reasoning" in caps_in:
        strengths.append("reasoning")
        seed["reasoning_quality"] = max(int(seed["reasoning_quality"]), 3)
    if any(k in low for k in ("vision", "minicpm-v", "vl", "llava")):
        strengths.append("vision")
    if "instruct" in low or "chat" in low:
        strengths.append("instruction_following")
        if "code_generation" not in strengths and "coder" not in low:
            strengths.append("code_generation")  # chat 指令模型默认可 codegen

    if is_local and (size_gb >= 7 or any(t in low for t in ("12b", "14b", "27b", "32b", "70b"))):
        weaknesses.append("long_prompt_local")

    # Dedupe
    seed["strength_areas"] = list(dict.fromkeys(strengths))
    seed["weakness_areas"] = list(dict.fromkeys(weaknesses))
    if is_local:
        seed["context_window"] = min(int(seed.get("context_window") or 32768), 131072)
    else:
        seed["context_window"] = max(int(seed.get("context_window") or 32768), 65536)
    return seed


def _as_dict(raw: Any) -> Dict[str, Any]:
    if isinstance(raw, Mapping):
        return dict(raw)
    return {}


def _yaml_seed(model_name: str, profile_data: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    """从 llm_profile.model_capabilities 取种子（精确名，再模糊包含）。"""
    caps = _as_dict((profile_data or {}).get("model_capabilities"))
    name = str(model_name or "").strip()
    if not name:
        return dict(_EMPTY_DEFAULTS)
    seed = caps.get(name)
    if isinstance(seed, Mapping):
        return dict(seed)
    for cn, cc in caps.items():
        if not isinstance(cc, Mapping):
            continue
        cns = str(cn)
        if name in cns or cns in name:
            return dict(cc)
    return dict(_EMPTY_DEFAULTS)


def _layers_from_metadata(metadata_json: Any) -> Dict[str, Dict[str, Any]]:
    """解析 metadata_json → {_layers: {discovered|evidence|human_review: patch}}。"""
    meta = metadata_json
    if isinstance(meta, str):
        try:
            meta = json.loads(meta) if meta.strip() else {}
        except Exception:
            meta = {}
    meta = _as_dict(meta)
    profile = _as_dict(meta.get("capability_profile"))
    layers = _as_dict(profile.get("_layers"))
    out: Dict[str, Dict[str, Any]] = {}
    for key in (SOURCE_DISCOVERED, SOURCE_EVIDENCE, SOURCE_HUMAN):
        layer = layers.get(key)
        if isinstance(layer, Mapping):
            out[key] = dict(layer)
    return out


def _combine_layer_maps(*layer_maps: Mapping[str, Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """合并多层来源；同名层后者覆盖字段（调用方按优先级传入）。"""
    out: Dict[str, Dict[str, Any]] = {}
    for m in layer_maps:
        for key, layer in (m or {}).items():
            if not isinstance(layer, Mapping):
                continue
            prev = dict(out.get(key) or {})
            _merge_layer(prev, layer)
            out[key] = prev
    return out


def _merge_layer(base: MutableMapping[str, Any], overlay: Mapping[str, Any]) -> None:
    """就地合并一层：list 键并集，其余键覆盖（跳过 _ 前缀元数据）。"""
    for key, val in overlay.items():
        if str(key).startswith("_"):
            continue
        if key in _LIST_UNION_KEYS:
            prev = base.get(key) or []
            if not isinstance(prev, list):
                prev = list(prev) if prev else []
            add = list(val) if isinstance(val, (list, tuple, set)) else ([val] if val else [])
            merged: List[Any] = []
            seen = set()
            for item in list(prev) + add:
                s = str(item)
                if s in seen:
                    continue
                seen.add(s)
                merged.append(item)
            base[key] = merged
        elif isinstance(val, Mapping) and isinstance(base.get(key), Mapping):
            nested = dict(base[key])
            nested.update(dict(val))
            base[key] = nested
        else:
            base[key] = val


def get_capability_profile(
    model_name: str,
    *,
    profile_data: Optional[Mapping[str, Any]] = None,
    metadata_json: Any = None,
    extra_layers: Optional[Mapping[str, Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """合并能力画像：discovered < YAML < evidence < human_review。

    discovered 仅填无 YAML 名条目的缺口；有 YAML 精确种子时跳过 discovered
   （避免 list 并集把启发式弱点污染 YAML 空 weakness_areas）。

    Args:
        model_name: 模型名（如 deepseek-chat）。
        profile_data: llm_profile 全量（含 model_capabilities 种子）。
        metadata_json: adapters.metadata_json 原文或已解析 dict；
            None 时不读库（调用方可先 load_adapter_metadata）。
        extra_layers: 旁路 store 的层（通常含 discovered）。

    Returns:
        合并后的能力 dict（含 weakness_areas 等）；带 ``_merge_sources`` 审计字段。
    """
    merged: Dict[str, Any] = {
        k: (list(v) if isinstance(v, list) else v) for k, v in _EMPTY_DEFAULTS.items()
    }
    sources: List[str] = ["defaults"]

    layers = _layers_from_metadata(metadata_json) if metadata_json is not None else {}
    if extra_layers:
        layers = _combine_layer_maps(layers, extra_layers)

    has_yaml_exact = _has_yaml_named_seed(model_name, profile_data)
    # YAML 精确种子优先：discovered 不参与，防止并集污染
    if SOURCE_DISCOVERED in layers and not has_yaml_exact:
        _merge_layer(merged, layers[SOURCE_DISCOVERED])
        sources.append(SOURCE_DISCOVERED)

    yaml_caps = _yaml_seed(model_name, profile_data)
    if has_yaml_exact:
        _merge_layer(merged, yaml_caps)
        sources.append("yaml_seed")
    elif yaml_caps and any(
        yaml_caps.get(k) != _EMPTY_DEFAULTS.get(k)
        for k in ("reasoning_quality", "context_window", "strength_areas")
    ):
        # fuzzy YAML match (name contains)
        _merge_layer(merged, yaml_caps)
        sources.append("yaml_seed_fuzzy")

    if SOURCE_EVIDENCE in layers:
        _merge_layer(merged, layers[SOURCE_EVIDENCE])
        sources.append(SOURCE_EVIDENCE)
    if SOURCE_HUMAN in layers:
        _merge_layer(merged, layers[SOURCE_HUMAN])
        sources.append(SOURCE_HUMAN)

    for k, v in _EMPTY_DEFAULTS.items():
        merged.setdefault(k, v if not isinstance(v, list) else list(v))

    merged["_merge_sources"] = sources
    return merged


def load_adapter_metadata(model_name: str) -> Optional[Any]:
    """按模型名查 adapters.metadata_json（命中 models_json 或 local-scan id）。

    Args:
        model_name: 模型名。

    Returns:
        metadata_json 字符串或 dict；未命中返回 None。
    """
    name = str(model_name or "").strip()
    if not name:
        return None
    try:
        from .paths import execution_db_path

        db_path = execution_db_path()
    except Exception:
        return None
    import os

    if not db_path or not os.path.isfile(db_path):
        return None
    try:
        conn = sqlite3.connect(db_path, timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            cols = {str(r[1]) for r in conn.execute("PRAGMA table_info(adapters)").fetchall()}
            if "metadata_json" not in cols:
                return None
            rows = conn.execute(
                "SELECT adapter_id, models_json, metadata_json FROM adapters "
                "WHERE status='active'"
            ).fetchall()
        finally:
            conn.close()
    except Exception:
        _log.debug("load_adapter_metadata failed for %s", name, exc_info=True)
        return None

    for row in rows:
        d = dict(row)
        aid = str(d.get("adapter_id") or "")
        if aid.startswith("local-scan:") and aid.endswith(f":{name}"):
            return d.get("metadata_json")
        raw_models = d.get("models_json") or "[]"
        try:
            model_list = json.loads(raw_models) if isinstance(raw_models, str) else raw_models
        except Exception:
            model_list = []
        if not isinstance(model_list, list):
            continue
        for entry in model_list:
            en = entry.get("name") if isinstance(entry, dict) else str(entry)
            if en == name:
                return d.get("metadata_json")
    return None


def resolve_capability_profile(
    model_name: str,
    *,
    profile_data: Optional[Mapping[str, Any]] = None,
) -> Dict[str, Any]:
    """选模热路径：YAML 种子 + DB/旁路 store 层合并。

    Args:
        model_name: 模型名。
        profile_data: llm_profile 数据；None 时自动加载 llm_profile.yaml。
    """
    data = profile_data if profile_data is not None else _load_llm_profile_data()
    meta = None
    try:
        meta = load_adapter_metadata(model_name)
    except Exception:
        _log.debug("resolve load metadata skipped", exc_info=True)
    extra = None
    try:
        store = _load_profiles_store()
        entry = store.get(str(model_name or "").strip())
        if isinstance(entry, Mapping):
            extra = _layers_from_metadata({"capability_profile": entry})
    except Exception:
        _log.debug("resolve store layers skipped", exc_info=True)
    return get_capability_profile(
        model_name,
        profile_data=data,
        metadata_json=meta,
        extra_layers=extra,
    )


def upsert_capability_profile(
    model_name: str,
    patch: Mapping[str, Any],
    *,
    source: str = SOURCE_EVIDENCE,
    purpose: str = "",
) -> bool:
    """将证据/人工补丁写入 adapters.metadata_json.capability_profile。

    Args:
        model_name: 模型名。
        patch: 要合并的字段（如 weakness_areas）。
        source: ``evidence`` / ``human_review`` / ``discovered``。
        purpose: 可选用途标记，写入 purpose_notes。

    Returns:
        是否成功写入 adapter 行或旁路 store。
    """
    name = str(model_name or "").strip()
    src = str(source or "").strip()
    if not name or src not in _VALID_SOURCES:
        return False
    if not isinstance(patch, Mapping) or not patch:
        return False

    clean_patch = {
        k: v for k, v in patch.items() if not str(k).startswith("_") or k == "_inferred"
    }
    if purpose:
        notes = dict(clean_patch.get("purpose_notes") or {})
        if not isinstance(notes, dict):
            notes = {}
        notes[str(purpose)] = notes.get(str(purpose)) or src
        clean_patch["purpose_notes"] = notes

    now = time.time()
    updated = 0

    try:
        from .paths import execution_db_path

        db_path = execution_db_path()
    except Exception:
        db_path = ""
    import os

    if db_path and os.path.isfile(db_path):
        try:
            conn = sqlite3.connect(db_path, timeout=5.0)
            conn.row_factory = sqlite3.Row
            try:
                cols = {
                    str(r[1])
                    for r in conn.execute("PRAGMA table_info(adapters)").fetchall()
                }
                if "metadata_json" in cols:
                    rows = conn.execute(
                        "SELECT adapter_id, models_json, metadata_json FROM adapters "
                        "WHERE status='active'"
                    ).fetchall()
                    for row in rows:
                        d = dict(row)
                        aid = str(d.get("adapter_id") or "")
                        match = False
                        if aid.startswith("local-scan:") and aid.endswith(f":{name}"):
                            match = True
                        else:
                            raw_models = d.get("models_json") or "[]"
                            try:
                                model_list = (
                                    json.loads(raw_models)
                                    if isinstance(raw_models, str)
                                    else raw_models
                                )
                            except Exception:
                                model_list = []
                            if isinstance(model_list, list):
                                for entry in model_list:
                                    en = (
                                        entry.get("name")
                                        if isinstance(entry, dict)
                                        else str(entry)
                                    )
                                    if en == name:
                                        match = True
                                        break
                        if not match:
                            continue

                        meta_raw = d.get("metadata_json") or "{}"
                        try:
                            meta = (
                                json.loads(meta_raw)
                                if isinstance(meta_raw, str)
                                else dict(meta_raw or {})
                            )
                        except Exception:
                            meta = {}
                        if not isinstance(meta, dict):
                            meta = {}
                        profile = _as_dict(meta.get("capability_profile"))
                        layers = _as_dict(profile.get("_layers"))
                        existing = _as_dict(layers.get(src))
                        _merge_layer(existing, clean_patch)
                        layers[src] = existing
                        profile["_layers"] = layers
                        profile["_updated_at"] = now
                        src_list = list(profile.get("_sources") or [])
                        if src not in src_list:
                            src_list.append(src)
                        profile["_sources"] = src_list
                        meta["capability_profile"] = profile
                        conn.execute(
                            "UPDATE adapters SET metadata_json=?, updated_at=? "
                            "WHERE adapter_id=?",
                            (json.dumps(meta, ensure_ascii=False), now, aid),
                        )
                        updated += 1
                    if updated:
                        conn.commit()
            finally:
                conn.close()
        except Exception:
            _log.warning(
                "upsert_capability_profile adapter write failed model=%s",
                name,
                exc_info=True,
            )

    # Always mirror into sidecar store so models without adapter rows still resolve
    try:
        store = _load_profiles_store()
        entry = _as_dict(store.get(name))
        layers = _as_dict(entry.get("_layers"))
        existing = _as_dict(layers.get(src))
        _merge_layer(existing, clean_patch)
        layers[src] = existing
        entry["_layers"] = layers
        entry["_updated_at"] = now
        src_list = list(entry.get("_sources") or [])
        if src not in src_list:
            src_list.append(src)
        entry["_sources"] = src_list
        store[name] = entry
        if _save_profiles_store(store):
            updated += 1
    except Exception:
        _log.warning(
            "upsert_capability_profile store write failed model=%s", name, exc_info=True
        )

    return updated > 0


def ensure_capability_profile(
    model_name: str,
    *,
    provider: str = "",
    model_type: str = "chat",
    size: int = 0,
    capabilities: Optional[List[str]] = None,
    profile_data: Optional[Mapping[str, Any]] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """确保模型有可解析画像：有 YAML 精确种子则跳过写入；否则 upsert discovered。

    Args:
        model_name: 模型名。
        provider: 提供方。
        model_type: 类型。
        size: 体积 bytes。
        capabilities: 粗标签。
        profile_data: llm_profile；None 时自动加载。
        force: True 时即使已有 discovered 也重写推断（YAML 精确种子仍跳过）。

    Returns:
        当前 resolve 后的画像 dict。
    """
    name = str(model_name or "").strip()
    if not name:
        return dict(_EMPTY_DEFAULTS)

    data = profile_data if profile_data is not None else _load_llm_profile_data()
    # YAML 精确种子永远不写 discovered（force 也不覆盖）
    if _has_yaml_named_seed(name, data):
        return resolve_capability_profile(name, profile_data=data)

    # Skip if discovered already present (unless force)
    if not force:
        try:
            meta = load_adapter_metadata(name)
            layers = _layers_from_metadata(meta) if meta is not None else {}
            store = _load_profiles_store()
            entry = store.get(name)
            if isinstance(entry, Mapping):
                layers = _combine_layer_maps(
                    layers, _layers_from_metadata({"capability_profile": entry})
                )
            if SOURCE_DISCOVERED in layers and layers[SOURCE_DISCOVERED]:
                return resolve_capability_profile(name, profile_data=data)
        except Exception:
            _log.debug("ensure precheck skipped", exc_info=True)

    seed = infer_capability_seed(
        name,
        provider=provider,
        model_type=model_type,
        size=int(size or 0),
        capabilities=list(capabilities or []),
    )
    upsert_capability_profile(name, seed, source=SOURCE_DISCOVERED, purpose="ensure")
    return resolve_capability_profile(name, profile_data=data)


def ensure_capability_profiles_for_models(
    models: List[Any],
    *,
    profile_data: Optional[Mapping[str, Any]] = None,
    force: bool = False,
) -> Dict[str, Any]:
    """批量为 ModelInfo（或 duck-type）补齐 discovered 画像。

    Args:
        models: 含 name/provider/type/size/capabilities 的对象列表。
        profile_data: llm_profile；None 时自动加载。
        force: 是否强制重写 discovered（YAML 精确种子仍跳过）。

    Returns:
        ``{ensured: N, skipped: M, names: [...]}``。
    """
    data = profile_data if profile_data is not None else _load_llm_profile_data()
    ensured = 0
    skipped = 0
    names: List[str] = []
    for m in models or []:
        if isinstance(m, Mapping):
            name = str(m.get("name") or "").strip()
            provider = str(m.get("provider") or "")
            mtype = str(m.get("type") or m.get("model_type") or "chat")
            size = int(m.get("size") or 0)
            caps = list(m.get("capabilities") or [])
            enabled = bool(m.get("enabled", True))
        else:
            name = str(getattr(m, "name", "") or "").strip()
            provider = str(getattr(m, "provider", "") or "")
            raw_type = getattr(m, "type", None)
            mtype = str(
                getattr(raw_type, "value", raw_type) if raw_type is not None else "chat"
            )
            size = int(getattr(m, "size", 0) or 0)
            caps = list(getattr(m, "capabilities", None) or [])
            enabled = bool(getattr(m, "enabled", True))
        if not name or not enabled:
            skipped += 1
            continue
        if _has_yaml_named_seed(name, data):
            skipped += 1
            continue
        ensure_capability_profile(
            name,
            provider=provider,
            model_type=mtype,
            size=size,
            capabilities=caps,
            profile_data=data,
            force=force,
        )
        ensured += 1
        names.append(name)
    return {"ensured": ensured, "skipped": skipped, "names": names}


__all__ = [
    "SOURCE_EVIDENCE",
    "SOURCE_HUMAN",
    "SOURCE_DISCOVERED",
    "infer_capability_seed",
    "get_capability_profile",
    "load_adapter_metadata",
    "resolve_capability_profile",
    "upsert_capability_profile",
    "ensure_capability_profile",
    "ensure_capability_profiles_for_models",
]
