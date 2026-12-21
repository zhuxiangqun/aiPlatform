"""Compat shim — prefer ``core.apps.document_intelligence.answer_generator`` (F2-7)."""

from core.harness.shim_deprecation import emit_shim_deprecation

emit_shim_deprecation(
    "harness.generation",
    canonical="core.apps.document_intelligence.answer_generator",
    retire_by="2027-06-20",
)

from core.apps.document_intelligence.answer_generator import (  # noqa: E402
    build_rag_user_message,
    generate_answer,
    generate_stream_answer,
)

__all__ = ["generate_answer", "generate_stream_answer", "build_rag_user_message"]
