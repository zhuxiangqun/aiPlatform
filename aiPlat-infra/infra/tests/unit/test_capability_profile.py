"""capability_profile SSOT: merge precedence + evidence upsert + code weakness scoring."""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest
import yaml

# 临时 SQLite adapters 表；physical_merge_gates 要求标记 integration
pytestmark = pytest.mark.integration

_INFRA_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(_INFRA_ROOT))

from infra.management.model.capability_profile import (  # noqa: E402
    SOURCE_EVIDENCE,
    SOURCE_HUMAN,
    get_capability_profile,
    resolve_capability_profile,
    upsert_capability_profile,
)
from infra.management.model.manager import (  # noqa: E402
    _capability_profile_for,
    _filter_capability,
    _score_model,
)
from infra.management.schemas import ModelInfo, ModelSource, ModelType  # noqa: E402


def _profile() -> dict:
    path = _INFRA_ROOT / "config" / "infra" / "llm_profile.yaml"
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def _mk(name: str, *, provider: str = "deepseek") -> ModelInfo:
    return ModelInfo(
        id=f"id-{name}",
        name=name,
        type=ModelType.CHAT,
        source=ModelSource.EXTERNAL,
        provider=provider,
        enabled=True,
        size=0,
    )


class _Res:
    ram_bytes = 16 * 1024**3
    ram_total_bytes = 16 * 1024**3
    vram_bytes = 0
    disk_free_bytes = 100 * 1024**3
    gpu_compatible = False
    gpu_vendor = ""


def _adapters_db(tmp_path: Path, model_name: str = "deepseek-reasoner") -> Path:
    db = tmp_path / "aiplat_executions.sqlite3"
    conn = sqlite3.connect(str(db))
    conn.execute(
        """
        CREATE TABLE adapters (
            adapter_id TEXT PRIMARY KEY,
            name TEXT,
            provider TEXT,
            models_json TEXT,
            metadata_json TEXT,
            status TEXT,
            updated_at REAL
        )
        """
    )
    conn.execute(
        """
        INSERT INTO adapters (
            adapter_id, name, provider, models_json, metadata_json, status, updated_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            "adapter-ds",
            "DeepSeek",
            "deepseek",
            json.dumps([{"name": model_name}, {"name": "deepseek-chat"}]),
            "{}",
            "active",
            0,
        ),
    )
    conn.commit()
    conn.close()
    return db


def test_merge_yaml_seed_only():
    profile = _profile()
    caps = get_capability_profile("deepseek-chat", profile_data=profile, metadata_json=None)
    assert caps.get("reasoning_quality", 0) >= 1
    assert "yaml_seed" in caps.get("_merge_sources", [])


def test_merge_evidence_over_yaml():
    profile = {
        "model_capabilities": {
            "m1": {
                "reasoning_quality": 5,
                "weakness_areas": [],
                "context_window": 8000,
            }
        }
    }
    meta = {
        "capability_profile": {
            "_layers": {
                SOURCE_EVIDENCE: {
                    "weakness_areas": ["structured_file_output"],
                    "reasoning_quality": 3,
                }
            }
        }
    }
    caps = get_capability_profile("m1", profile_data=profile, metadata_json=meta)
    assert caps["reasoning_quality"] == 3
    assert "structured_file_output" in caps["weakness_areas"]
    assert SOURCE_EVIDENCE in caps["_merge_sources"]


def test_merge_human_over_evidence():
    profile = {"model_capabilities": {"m1": {"reasoning_quality": 2}}}
    meta = {
        "capability_profile": {
            "_layers": {
                SOURCE_EVIDENCE: {"reasoning_quality": 4},
                SOURCE_HUMAN: {"reasoning_quality": 5},
            }
        }
    }
    caps = get_capability_profile("m1", profile_data=profile, metadata_json=meta)
    assert caps["reasoning_quality"] == 5
    assert caps["_merge_sources"][-1] == SOURCE_HUMAN


def test_upsert_and_resolve(monkeypatch, tmp_path):
    db = _adapters_db(tmp_path, "deepseek-reasoner")
    monkeypatch.setenv("AIPLAT_EXECUTION_DB_PATH", str(db))
    ok = upsert_capability_profile(
        "deepseek-reasoner",
        {"weakness_areas": ["structured_file_output", "code_generation"]},
        source=SOURCE_EVIDENCE,
        purpose="code_gen",
    )
    assert ok is True
    caps = resolve_capability_profile(
        "deepseek-reasoner",
        profile_data={
            "model_capabilities": {
                "deepseek-reasoner": {"reasoning_quality": 4, "weakness_areas": []}
            }
        },
    )
    assert "structured_file_output" in caps["weakness_areas"]
    assert "code_generation" in caps["weakness_areas"]


def test_code_gen_filters_structured_weakness():
    profile_data = {
        "model_capabilities": {
            "bad-coder": {
                "reasoning_quality": 5,
                "context_window": 32000,
                "hallucination_rate": 0.04,
                "weakness_areas": ["structured_file_output"],
                "strength_areas": ["code_generation"],
            }
        },
        "purpose_profiles": {
            "code_gen": {
                "require": {"reasoning_quality": 2, "context_window": 16000},
                "weights": {"reasoning": 1.5, "latency": -2.0},
            }
        },
    }
    model = _mk("bad-coder")
    purpose_profile = profile_data["purpose_profiles"]["code_gen"]
    assert _filter_capability(model, "code_gen", purpose_profile, profile_data) is False
    assert _filter_capability(model, "chat", {"require": {"type": "chat"}}, profile_data) is True


def test_score_penalizes_code_weakness():
    profile_data = {
        "model_capabilities": {
            "weak": {
                "reasoning_quality": 5,
                "hallucination_rate": 0.04,
                "context_window": 32000,
                "weakness_areas": ["structured_file_output", "code_generation"],
            },
            "strong": {
                "reasoning_quality": 5,
                "hallucination_rate": 0.04,
                "context_window": 32000,
                "weakness_areas": [],
            },
        },
        "purpose_profiles": {
            "code_gen": {
                "require": {},
                "weights": {"reasoning": 1.5, "latency": -2.0, "resource_pressure": 1.0},
            }
        },
        "default_scoring_weights": {
            "reasoning": 1.0,
            "latency": -1.0,
            "resource_pressure": 1.0,
            "gpu_compat": 1.0,
            "api_credential": 1.0,
            "cost": -1.0,
            "concurrency": 1.0,
            "quality": 1.0,
        },
    }
    purpose_profile = profile_data["purpose_profiles"]["code_gen"]
    res = _Res()
    weak_score = _score_model(
        _mk("weak"), "code_gen", purpose_profile, res, {}, profile_data
    )
    strong_score = _score_model(
        _mk("strong"), "code_gen", purpose_profile, res, {}, profile_data
    )
    assert strong_score > weak_score


def test_infer_coder_local_seed():
    from infra.management.model.capability_profile import infer_capability_seed

    seed = infer_capability_seed(
        "qwen2.5-coder:7b-16k", provider="ollama", model_type="chat", size=int(4.7 * 1024**3)
    )
    assert "code_generation" in seed["strength_areas"]
    assert seed["reasoning_quality"] >= 3


def test_infer_chat_not_poisoned_by_reasoning_tag():
    """Provider coarse 'reasoning' must not mark chat as structured-codegen-weak."""
    from infra.management.model.capability_profile import infer_capability_seed

    seed = infer_capability_seed(
        "deepseek-chat",
        provider="deepseek",
        model_type="chat",
        capabilities=["chat", "reasoning"],
    )
    assert "code_generation" not in seed["weakness_areas"]
    assert "structured_file_output" not in seed["weakness_areas"]
    assert "code_generation" in seed["strength_areas"]


def test_infer_embed_excluded_from_code():
    from infra.management.model.capability_profile import infer_capability_seed

    seed = infer_capability_seed(
        "mxbai-embed-large:latest", provider="ollama", model_type="embedding"
    )
    assert "code_generation" in seed["weakness_areas"]
    assert seed["reasoning_quality"] == 1


def test_ensure_writes_discovered(monkeypatch, tmp_path):
    from infra.management.model.capability_profile import (
        SOURCE_DISCOVERED,
        ensure_capability_profile,
        resolve_capability_profile,
    )

    store = tmp_path / "caps.json"
    monkeypatch.setenv("AIPLAT_MODEL_CAPABILITY_STORE", str(store))
    monkeypatch.setenv("AIPLAT_EXECUTION_DB_PATH", str(tmp_path / "missing.sqlite3"))
    out = ensure_capability_profile(
        "batiai/qwen3.5-9b:latest",
        provider="ollama",
        model_type="chat",
        size=int(5 * 1024**3),
        profile_data={"model_capabilities": {}},
        force=True,
    )
    assert out.get("reasoning_quality", 0) >= 1
    caps = resolve_capability_profile(
        "batiai/qwen3.5-9b:latest", profile_data={"model_capabilities": {}}
    )
    assert SOURCE_DISCOVERED in caps.get("_merge_sources", [])


def test_code_gen_has_no_model_name_override():
    """Phase 3: code_gen must not point-name a model via model_overrides."""
    profile = _profile()
    assert not (profile.get("model_overrides") or {}).get("code_gen")


def test_reasoner_seed_filtered_for_code_gen(monkeypatch, tmp_path):
    """Seed weakness (not name lock) keeps reasoner out of code_gen candidates."""
    # Isolate from live ~/.aiplat store / execution DB
    monkeypatch.setenv("AIPLAT_MODEL_CAPABILITY_STORE", str(tmp_path / "caps.json"))
    monkeypatch.setenv("AIPLAT_EXECUTION_DB_PATH", str(tmp_path / "missing.sqlite3"))
    profile = _profile()
    purpose_profile = profile["purpose_profiles"]["code_gen"]
    reasoner = _mk("deepseek-reasoner")
    chat = _mk("deepseek-chat")
    assert _filter_capability(reasoner, "code_gen", purpose_profile, profile) is False
    assert _filter_capability(chat, "code_gen", purpose_profile, profile) is True


def test_yaml_exact_ignores_poisoned_discovered(monkeypatch, tmp_path):
    """YAML exact seed must not union-inherit discovered code weaknesses."""
    store = tmp_path / "caps.json"
    monkeypatch.setenv("AIPLAT_MODEL_CAPABILITY_STORE", str(store))
    monkeypatch.setenv("AIPLAT_EXECUTION_DB_PATH", str(tmp_path / "missing.sqlite3"))
    upsert_capability_profile(
        "deepseek-chat",
        {
            "weakness_areas": ["structured_file_output", "code_generation"],
            "strength_areas": ["chat"],
        },
        source="discovered",
        purpose="poison",
    )
    profile = _profile()
    caps = resolve_capability_profile("deepseek-chat", profile_data=profile)
    assert "yaml_seed" in caps.get("_merge_sources", [])
    assert "discovered" not in caps.get("_merge_sources", [])
    assert "code_generation" not in (caps.get("weakness_areas") or [])
    assert _filter_capability(
        _mk("deepseek-chat"), "code_gen", profile["purpose_profiles"]["code_gen"], profile
    )


def test_capability_profile_for_uses_ssot(monkeypatch):
    profile = {
        "model_capabilities": {"x": {"reasoning_quality": 2, "weakness_areas": []}}
    }

    def _fake_resolve(name, profile_data=None):
        return {
            "reasoning_quality": 9,
            "weakness_areas": ["structured_file_output"],
            "_merge_sources": ["yaml_seed", SOURCE_EVIDENCE],
        }

    monkeypatch.setattr(
        "infra.management.model.capability_profile.resolve_capability_profile",
        _fake_resolve,
    )
    caps = _capability_profile_for("x", profile)
    assert caps["reasoning_quality"] == 9
