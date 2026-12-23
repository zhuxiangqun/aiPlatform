"""P1b: BOM 发射 Tool/MCP draft；验收 #5 同 fail_code。"""
from __future__ import annotations

from core.harness.maintenance.asset_admit import (
    FAIL_BOUNDARY,
    admit_agent_app_artifact,
    emit_bom_capability_drafts,
    is_empty_skill_body,
    products_from_agent_app_text,
    validate_capability_bom,
)


def test_is_empty_skill_body():
    assert is_empty_skill_body("") is True
    assert is_empty_skill_body("---\nname: x\n---\n仅 SOP 标题\n") is True
    fat = "---\nname: x\n---\n### 输入校验\n检查 url\n### 核心处理\n调用 API\n### 错误处理\n失败返回\n" + ("x" * 40)
    assert is_empty_skill_body(fat) is False


def test_emit_bom_tool_and_mcp_drafts():
    raw = "## FILE: apps/demo/agents/orch/AGENT.md\n---\nname: orch\n---\nHi\n"
    arch = {
        "capability_bom": [
            {"kind": "tool", "name": "http_ping", "reason": "单次副作用 HTTP", "bind_or_create": "create"},
            {"kind": "mcp", "name": "ext_box", "reason": "外部进程 stdio", "bind_or_create": "create"},
            {"kind": "agent", "name": "orch", "bind_or_create": "create"},
        ]
    }
    new_raw, meta = emit_bom_capability_drafts(raw, architecture=arch, app_name="demo")
    assert "tool:http_ping" in meta["emitted"]
    assert "mcp:ext_box" in meta["emitted"]
    assert "tools/http_ping.py.draft" in new_raw
    assert "TOOL_DEF" in new_raw
    assert "mcps/ext_box/server.yaml" in new_raw
    products = products_from_agent_app_text(new_raw)
    keys = {(p["kind"], p["name"]) for p in products}
    assert ("tool", "http_ping") in keys
    assert ("mcp", "ext_box") in keys


def test_acceptance_5_same_fail_code_bom_and_admit():
    """该 Tool 却空 Skill → BOM 闸门与 admit 均为 boundary_kind_mismatch。"""
    bom = [{
        "kind": "skill",
        "name": "http_call",
        "reason": "需要单次副作用 HTTP 调用",
        "bind_or_create": "create",
    }]
    empty_skill = (
        "## FILE: apps/demo/skills/http_call/SKILL.md\n"
        "---\nname: http_call\nexecution_type: prompt\n---\n仅 SOP 标题\n"
    )
    products = products_from_agent_app_text(empty_skill)
    gate = validate_capability_bom(
        bom, products, raw=empty_skill,
    )
    assert gate["bom_ok"] is False
    assert any(m.get("fail_code") == FAIL_BOUNDARY for m in gate["mismatches"])

    batch = admit_agent_app_artifact(
        empty_skill,
        app_name="demo",
        architecture={"capability_bom": bom},
    )
    assert batch.get("fail_code") == FAIL_BOUNDARY
    assert batch["bom_ok"] is False
    # 资产回执亦同码
    assert any(
        isinstance(a, dict) and a.get("fail_code") == FAIL_BOUNDARY
        for a in (batch.get("assets") or [])
    )


def test_acceptance_5_bom_tool_but_empty_skill_product():
    bom = [{
        "kind": "tool",
        "name": "file_touch",
        "reason": "读写文件",
        "bind_or_create": "create",
    }]
    raw = (
        "## FILE: apps/demo/skills/file_touch/SKILL.md\n"
        "---\nname: file_touch\n---\n空 Skill\n"
    )
    products = products_from_agent_app_text(raw)
    gate = validate_capability_bom(bom, products, raw=raw)
    assert any(m.get("fail_code") == FAIL_BOUNDARY for m in gate["mismatches"])
    batch = admit_agent_app_artifact(raw, app_name="demo", architecture={"capability_bom": bom})
    assert batch.get("fail_code") == FAIL_BOUNDARY


def test_emit_then_admit_tool_draft_not_schedulable(tmp_path, monkeypatch):
    """发射的 tool draft → needs_impl / 不可调度。"""
    from core.harness.maintenance import asset_compat as ac
    from core.harness.maintenance.asset_admit import admit_capability_asset

    tools = tmp_path / "tools"
    tools.mkdir()
    draft = tools / "http_ping.py.draft"
    draft.write_text(
        'TOOL_DEF = {"name": "http_ping"}\n'
        'def execute(p): raise NotImplementedError\n',
        encoding="utf-8",
    )
    # compute against canonical .py path (draft sibling)
    py = tools / "http_ping.py"
    compat = ac.compute_tool_compat(py)
    assert compat["tier"] == "needs_impl"
    assert compat["schedulable"] is False
    rcpt = admit_capability_asset("tool", "http_ping", path=py, scope="app", app_name="demo")
    assert rcpt["mapped_tier"] == "needs_impl"
    assert rcpt["schedulable"] is False
