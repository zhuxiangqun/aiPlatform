"""Harness V1：skill verification pack → release_input.pack_pass。"""
from __future__ import annotations

from pathlib import Path

from core.apps.eval.service.release_input import run_pack_and_normalize_release_input
from core.harness.meta.skill_pack_v1 import (
    build_release_input_from_pack_result,
    default_packs_dir,
    run_skill_verification_pack,
)


def test_default_pack_pass_when_context_complete():
    packs = default_packs_dir()
    assert (packs / "default.v1.yaml").is_file()
    result = run_skill_verification_pack(
        "default.v1",
        context={
            "skill_files": {"demo_skill"},
            "architecture": {
                "skill_routing": {"demo_skill": "worker"},
                "harness_intent": {
                    "context_isolation": "not_need",
                    "parallelism": "serial",
                    "multi_model_debate": "no",
                },
            },
        },
        packs_dir=packs,
    )
    assert result["pack_pass"] is True
    assert result["skill_pack_id"] == "default.v1"
    assert result["accuracy_claim"] is False
    assert result["contract_gates"]["skill_routing_has_files"] is True
    assert result["contract_gates"]["harness_intent_present"] is True


def test_pack_fail_missing_named_skill():
    result = run_skill_verification_pack(
        "default.v1",
        context={
            "skill_files": set(),
            "architecture": {
                "skill_routing": {},
                "harness_intent": {"parallelism": "serial"},
            },
        },
        packs_dir=default_packs_dir(),
    )
    assert result["pack_pass"] is False
    assert "named-demo-skill" in result.get("failed_case_ids", [])


def test_build_release_input_and_normalize():
    pack_result, ri = run_pack_and_normalize_release_input(
        "default.v1",
        context={
            "skill_files": {"demo_skill"},
            "architecture": {
                "skill_routing": {"demo_skill": "a"},
                "harness_intent": {"parallelism": "serial"},
            },
        },
        packs_dir=default_packs_dir(),
    )
    assert pack_result["pack_pass"] is True
    assert ri is not None
    assert ri["verification"]["pack_pass"] is True
    assert ri["verification"]["skill_pack_id"] == "default.v1"
    assert ri["honesty"]["accuracy_claim"] is False


def test_negative_skill_present_fails(tmp_path: Path):
    pack = tmp_path / "neg.yaml"
    pack.write_text(
        """
pack_id: neg.v1
cases:
  - id: ban-evil
    kind: negative
    skill: evil_tool
    expect: absent
""",
        encoding="utf-8",
    )
    bad = run_skill_verification_pack(
        str(pack),
        context={"skill_files": {"evil_tool"}, "architecture": {}},
    )
    assert bad["pack_pass"] is False
    good = run_skill_verification_pack(
        str(pack),
        context={"skill_files": {"ok"}, "architecture": {}},
    )
    assert good["pack_pass"] is True
    ri = build_release_input_from_pack_result(bad)
    assert ri["verification"]["pack_pass"] is False
