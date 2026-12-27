"""域 prompt 回落表来自 workspace_seeds，非 prompt_loader 硬编码表。"""

from __future__ import annotations


def test_domain_prompt_defaults_load_from_seed():
    from core.harness.utils import prompt_loader as pl

    pl._domain_prompts_scanned = False
    defaults = pl._load_domain_prompt_defaults()
    assert "default" in defaults
    assert "fde-delivery" in defaults
    assert "AI领域专家" in (defaults.get("ai-knowledge") or "")
    # 硬编码表已移除
    assert not hasattr(pl, "_DOMAIN_PROMPT_DEFAULTS") or not getattr(
        pl, "_DOMAIN_PROMPT_DEFAULTS", None
    )


def test_scan_registers_seed_fallback(monkeypatch, tmp_path):
    from core.harness.utils import prompt_loader as pl

    monkeypatch.setenv("AIPLAT_HOME", str(tmp_path))
    (tmp_path / "ontologies").mkdir()
    pl._domain_prompts_scanned = False
    # 清掉可能已注册的 domain-prompt-*
    for k in list(pl._DEFAULT_PROMPTS):
        if k.startswith("domain-prompt-"):
            pl._DEFAULT_PROMPTS.pop(k, None)
    pl._scan_domain_prompts(_force=True)
    assert "domain-prompt-fde-delivery" in pl._DEFAULT_PROMPTS
    assert "domain-prompt-default" in pl._DEFAULT_PROMPTS
