"""AIPLAT_VERTICAL_ACTION_SEEDS：仓内垂直 Action YAML 可选安装门禁。"""
from __future__ import annotations

from unittest.mock import AsyncMock

from core.harness.ontology_engine.action_registry import AsyncActionRegistry
from core.harness.ontology_engine.builtin_actions import register_all


def test_vertical_action_seeds_off_skips_workspace_yaml(monkeypatch):
    """AIPLAT_VERTICAL_ACTION_SEEDS=0 时不注册 workspace_seeds/actions 合同。"""
    monkeypatch.setenv("AIPLAT_VERTICAL_ACTION_SEEDS", "0")
    reg = AsyncActionRegistry(store=AsyncMock())
    register_all(reg)
    assert reg.get("customer_action:lock-service:accept_order") is None
    assert reg.get("customer_action:lock-service:assign_technician") is None


def test_vertical_action_seeds_on_loads_workspace_yaml(monkeypatch):
    """默认（或 =1）时垂直种子仍可注册。"""
    monkeypatch.setenv("AIPLAT_VERTICAL_ACTION_SEEDS", "1")
    reg = AsyncActionRegistry(store=AsyncMock())
    n = register_all(reg)
    assert n >= 5
    assert reg.get("customer_action:lock-service:accept_order") is not None
