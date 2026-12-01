"""Compat shim — prefer ``core.apps.evaluation.retrieval_quality_gate`` (F2-125)."""

from core.apps.evaluation import retrieval_quality_gate as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
