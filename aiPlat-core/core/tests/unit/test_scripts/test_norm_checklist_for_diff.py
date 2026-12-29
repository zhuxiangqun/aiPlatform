"""touch_globs 规范清单路由测试（P2）。"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
SCRIPTS = ROOT / "scripts"


def _load():
    path = SCRIPTS / "norm_checklist_for_diff.py"
    spec = importlib.util.spec_from_file_location("norm_checklist_for_diff", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["norm_checklist_for_diff"] = mod
    spec.loader.exec_module(mod)
    return mod


def test_path_matches_llm_profile():
    m = _load()
    assert m.path_matches(
        "aiPlat-infra/config/infra/llm_profile.yaml", "**/llm_profile.yaml"
    )
    assert m.path_matches(
        "aiPlat-core/core/harness/execution/pipeline_engine.py",
        "**/harness/execution/**",
    )


def test_model_paths_hit_model_norms():
    m = _load()
    hits = m.match_norms(["aiPlat-infra/config/infra/llm_profile.yaml"])
    ids = {h["id"] for h in hits}
    assert "NORM-MODEL-001" in ids
    assert "NORM-MODEL-002" in ids
    m2 = next(h for h in hits if h["id"] == "NORM-MODEL-002")
    assert m2["agent_checks"]
    fields = m.receipt_fields(hits, checklist_pass="not_applicable", arch_guard_pass=False)
    assert fields["norm_checklist_pass"] == "not_applicable"
    assert fields["arch_guard_pass"] is False
    assert "NORM-MODEL-002" in fields["norm_ids_checked"]
