"""A2: 引擎层 sys_llm_generate 旁路 allowlist ratchet（多文件扫描面）。"""
from __future__ import annotations

import importlib.util
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/check_pipeline_llm_bypass.py"


def _load_mod():
    import sys

    spec = importlib.util.spec_from_file_location("check_pipeline_llm_bypass", SCRIPT)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    # dataclasses on 3.9 needs module registered before exec
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def test_production_scan_targets_clean():
    """生产扫描面：4 处旁路均已标注且与 allowlist 对齐。"""
    mod = _load_mod()
    allowlist, targets = mod._load_allowlist(mod.ALLOWLIST_PATH)
    assert len(targets) >= 3
    violations, _warnings, sites = mod.check(allowlist, targets)
    assert sites, "expected at least one sys_llm_generate call"
    assert not violations, violations
    assert len(sites) == len(allowlist)


def test_missing_annotation_is_violation(tmp_path: Path):
    """未标注 bypass-ok 的调用必须违规。"""
    mod = _load_mod()
    engine = tmp_path / "pipeline_engine.py"
    engine.write_text(
        textwrap.dedent(
            """
            async def _sneaky():
                await sys_llm_generate(None, [])
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    violations, _, sites = mod.check({}, [engine])
    assert len(sites) == 1
    assert any("missing" in v for v in violations)


def test_unlisted_id_is_violation(tmp_path: Path):
    """bypass-ok id 不在 allowlist 时必须违规。"""
    mod = _load_mod()
    engine = tmp_path / "pe.py"
    engine.write_text(
        textwrap.dedent(
            """
            async def _run_stage_core():
                # bypass-ok: not_in_list
                await sys_llm_generate(None, [])
            """
        ).strip()
        + "\n",
        encoding="utf-8",
    )
    violations, _, _ = mod.check(
        {
            "workflow_canvas_llm": mod.AllowEntry(
                "workflow_canvas_llm", "_run_stage_core", "keep", "x"
            )
        },
        [engine],
    )
    assert any("not_in_list" in v or "not in" in v for v in violations)


def test_files_key_loads_multiple_targets(tmp_path: Path):
    """allowlist ``files:`` 列表须展开为多扫描目标。"""
    mod = _load_mod()
    a = tmp_path / "a.py"
    b = tmp_path / "b.py"
    a.write_text("async def f():\n    pass\n", encoding="utf-8")
    b.write_text("async def g():\n    pass\n", encoding="utf-8")
    # 相对 WORKSPACE 的路径：把 tmp 文件链进 allowlist 需绝对路径兼容
    # 这里直接测 DEFAULT 生产 allowlist 的 files 键形状
    allowlist, targets = mod._load_allowlist(mod.ALLOWLIST_PATH)
    assert isinstance(targets, list)
    assert all(isinstance(t, Path) for t in targets)
    assert {t.name for t in targets} >= {
        "pipeline_stage_core.py",
        "pipeline_skill_runner.py",
        "pipeline_healing.py",
    }
    assert "workflow_kb_rerank" not in allowlist
