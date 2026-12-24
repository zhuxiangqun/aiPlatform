"""P1-retire: sanitize 可绑/媒体存在性委托 HANDLERS + list_bindable，无工厂私有名单真源。"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from core.harness.execution import factory_artifact_sanitize as san


def _workspace_root() -> Path:
    return Path(__file__).resolve().parents[5]


def test_platform_media_canonical_matches_handlers():
    from core.apps.multimodal.media_skill_handlers import list_platform_media_skill_names

    cat = list_platform_media_skill_names()
    expected = set(cat.get("canonical") or [])
    got = san._platform_media_canonical_names()
    assert got == expected
    # 常见 Path0 媒体须在投影中（登记变更时本断言仍应成立）
    for name in (
        "speech_analyzer",
        "frame_analyzer",
        "video_downloader",
        "subtitle_extractor",
        "report_json_export",
    ):
        assert name in got, f"{name} missing from HANDLERS canonical"


def test_platform_tool_names_prefers_list_bindable(monkeypatch):
    monkeypatch.setattr(
        "core.harness.maintenance.asset_admit.list_bindable_capabilities",
        lambda kinds=None: {"tools": ["alpha_tool", "file_operations"]},
    )
    # 重新绑定：sanitize 内 import 在函数内，直接 patch asset_admit 即可
    names = san._platform_tool_names()
    assert "alpha_tool" in names
    assert "file_operations" in names


def test_platform_tool_names_fallback_when_empty(monkeypatch):
    monkeypatch.setattr(
        "core.harness.maintenance.asset_admit.list_bindable_capabilities",
        lambda kinds=None: {"tools": []},
    )
    names = san._platform_tool_names()
    assert "terminal" in names  # FALLBACK
    assert names == set(san._PLATFORM_TOOL_NAMES_FALLBACK)


def test_no_hardcoded_exclusive_media_set_in_sanitize_source():
    root = _workspace_root()
    text = (
        root / "aiPlat-core" / "core" / "harness" / "execution" / "factory_artifact_sanitize.py"
    ).read_text(encoding="utf-8")
    assert "_platform_media_canonical_names" in text
    assert 'exclusive = {\n                "speech_analyzer"' not in text
    assert "exclusive = _platform_media_canonical_names()" in text
    assert re_search_absent_platform_tool_ssot(text)


def re_search_absent_platform_tool_ssot(text: str) -> bool:
    import re

    assert not re.search(r"^_PLATFORM_TOOL_NAMES\s*=\s*frozenset", text, re.M)
    assert "_platform_tool_names" in text
    assert "_PLATFORM_TOOL_NAMES_FALLBACK" in text
    return True


def test_lifecycle_gates_still_pass_after_retire():
    root = _workspace_root()
    script = root / "scripts" / "check_capability_asset_lifecycle_gates.py"
    proc = subprocess.run(
        [sys.executable, str(script), "--ci"],
        cwd=str(root),
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr


def test_normalize_media_still_remaps_after_retire():
    """回归：媒体别名 remap 不因 P1-retire 回退。"""
    raw = """## FILE: ~/.aiplat/apps/demo/agent_manifest.json
{
  "app_name": "demo",
  "skill_routing": {"keyframe_extraction": "vision_agent"},
  "agents": [{"name": "vision_agent", "skills": ["keyframe_extraction"]}]
}
"""
    out, meta = san.normalize_media_skill_names(raw)
    assert meta.get("ok") is True
    assert "frame_analyzer" in out or (meta.get("remapped") or {})
