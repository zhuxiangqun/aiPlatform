"""OS Capability Envelope：矩阵加载、session 解析、诊断计数。"""
from __future__ import annotations

from core.harness.assembly.envelope import (
    _clear_envelope_diagnostics_for_tests,
    envelope_status_summary,
    load_envelope_matrix,
    note_assembler_used,
    note_envelope_hit,
    resolve_envelope_session_id,
    retrieval_budget_for_profile,
)


def setup_function():
    _clear_envelope_diagnostics_for_tests()


def test_matrix_has_always_gated_offline():
    matrix = load_envelope_matrix(reload=True)
    fams = matrix.get("families") or []
    planes = {str(f.get("plane")) for f in fams if isinstance(f, dict)}
    assert "always" in planes
    assert "gated" in planes
    assert "offline" in planes
    ids = {str(f.get("id")) for f in fams if isinstance(f, dict)}
    assert "session_binding" in ids
    assert "prompt_optimizer" in ids


def test_resolve_session_from_arg_and_trace():
    sid, src = resolve_envelope_session_id("s-arg")
    assert sid == "s-arg" and src == "arg"
    sid2, src2 = resolve_envelope_session_id(None, trace_context={"session_id": "s-tr"})
    assert sid2 == "s-tr" and src2 == "trace"
    sid3, src3 = resolve_envelope_session_id(None, trace_context={})
    assert sid3 is None and src3 == "missing"


def test_diagnostics_counters_and_summary():
    note_envelope_hit()
    note_assembler_used()
    summary = envelope_status_summary()
    assert summary["family_count"] >= 1
    assert summary["counters"]["envelope_hit"] >= 1
    assert summary["counters"]["assembler_used"] >= 1


def test_retrieval_budget_returns_known_value():
    budget = retrieval_budget_for_profile()
    assert budget in ("working_only", "full")


def test_react_inference_forwards_envelope_session():
    from core.harness.execution.loop.inference import _os_envelope_generate_kwargs
    from core.harness.interfaces.loop import LoopState

    st = LoopState()
    st.context["session_id"] = "conv-1"
    st.context["tenant_id"] = "t1"
    tc = {"run_id": "run-x"}
    kw = _os_envelope_generate_kwargs(st, tc)
    assert kw["session_id"] == "conv-1"
    assert tc["session_id"] == "conv-1"
    assert kw["extra_context"]["tenant_id"] == "t1"


def test_matrix_families_have_verify_and_entry():
    matrix = load_envelope_matrix(reload=True)
    for fam in matrix.get("families") or []:
        assert fam.get("id")
        assert fam.get("verify"), fam.get("id")
        assert fam.get("entry"), fam.get("id")
