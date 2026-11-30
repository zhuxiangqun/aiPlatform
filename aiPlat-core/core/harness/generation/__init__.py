"""Compat shim — prefer ``core.apps.document_intelligence.answer_generator`` (F2-7)."""

from core.apps.document_intelligence.answer_generator import (
    build_rag_user_message,
    generate_answer,
    generate_stream_answer,
)

__all__ = ["generate_answer", "generate_stream_answer", "build_rag_user_message"]
