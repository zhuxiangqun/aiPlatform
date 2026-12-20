"""note_model_capability_evidence → infra upsert (code purposes only)."""

from __future__ import annotations

from unittest.mock import patch

from core.harness.utils.model_injection import note_model_capability_evidence


def test_skips_non_code_purpose():
    with patch(
        "infra.management.model.capability_profile.upsert_capability_profile"
    ) as upsert:
        assert note_model_capability_evidence("m", "empty_response", purpose="chat") is False
        upsert.assert_not_called()


def test_writes_weakness_on_empty_code_gen():
    with patch(
        "infra.management.model.capability_profile.upsert_capability_profile",
        return_value=True,
    ) as upsert:
        ok = note_model_capability_evidence(
            "deepseek-reasoner", "empty_response", purpose="code_gen"
        )
        assert ok is True
        assert upsert.called
        args, kwargs = upsert.call_args
        assert args[0] == "deepseek-reasoner"
        assert "structured_file_output" in args[1]["weakness_areas"]
        assert "code_generation" in args[1]["weakness_areas"]
        assert kwargs.get("purpose") == "code_gen"


def test_file_write_trace_allows_without_code_purpose():
    with patch(
        "infra.management.model.capability_profile.upsert_capability_profile",
        return_value=True,
    ) as upsert:
        ok = note_model_capability_evidence(
            "m",
            "truncated_output",
            purpose="agent",
            trace_context={"uses_file_output": True},
        )
        assert ok is True
        upsert.assert_called_once()
