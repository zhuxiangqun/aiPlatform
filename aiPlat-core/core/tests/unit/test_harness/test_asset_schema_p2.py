"""P2: schema_ok 核心与 create/conformance/admit 共用。"""
from __future__ import annotations

from pathlib import Path

from core.harness.maintenance.asset_admit import FAIL_SCHEMA, admit_capability_asset
from core.harness.maintenance.asset_schema import (
    load_asset_schema_contract,
    schema_ok,
    validate_asset_text,
)

GOOD_SKILL = """---
name: demo_skill
description: 演示技能：支持查询与检索操作
execution_type: prompt
version: 1.0.0
status: enabled
triggers:
  - 查询
  - 检索
completion_criterion: FR-1 AC-1 查询返回非空结果
effects:
  - type: read
    resources: [filesystem:~/.aiplat]
    idempotent: true
    rollback_available: false
input_schema:
  query:
    type: string
    required: true
    description: 查询
output_schema:
  result:
    type: string
    required: true
    description: 结果
---

# 演示

SOP 正文
"""

BAD_SKILL = """```markdown
---
name: bad
---
hi
"""


def test_contract_loads_from_core():
    c = load_asset_schema_contract()
    assert c.get("error") is None
    assert "skill" in c and "agent" in c


def test_schema_ok_and_validate_parity():
    assert validate_asset_text(GOOD_SKILL, "skill") == []
    r = schema_ok("skill", text=GOOD_SKILL)
    assert r["ok"] is True and r["schema_ok"] is True and r["fail_code"] is None

    bad = validate_asset_text(BAD_SKILL, "skill")
    assert bad
    r2 = schema_ok("skill", text=BAD_SKILL)
    assert r2["ok"] is False
    assert r2["fail_code"] == FAIL_SCHEMA


def test_platform_conformance_delegates_to_core():
    """工厂 validate_text 与 core validate_asset_text 同结果。"""
    import sys
    from pathlib import Path as P

    root = P(__file__).resolve().parents[5]  # workspace root? 
    # test file: aiPlat-core/core/tests/unit/test_harness/ → parents[4]=aiPlat-core, [5]=workspace
    plat = P(__file__).resolve().parents[5] / "aiPlat-platform"
    if str(plat) not in sys.path:
        sys.path.insert(0, str(plat))
    from builder.generated_conformance import validate_text as plat_validate

    assert plat_validate(GOOD_SKILL, "skill") == validate_asset_text(GOOD_SKILL, "skill")
    assert plat_validate(BAD_SKILL, "skill") == validate_asset_text(BAD_SKILL, "skill")


def test_admit_attaches_schema_fail(tmp_path: Path):
    d = tmp_path / "thin"
    d.mkdir()
    (d / "SKILL.md").write_text(
        "---\nname: thin\ndescription: t\nexecution_type: prompt\n---\nHi.\n",
        encoding="utf-8",
    )
    rcpt = admit_capability_asset("skill", "thin", path=d)
    assert rcpt.get("schema_ok") is False
    assert rcpt.get("fail_code") == FAIL_SCHEMA
    assert rcpt.get("schema_violations")
