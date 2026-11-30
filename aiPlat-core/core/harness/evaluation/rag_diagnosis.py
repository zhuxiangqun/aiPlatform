"""Compat shim — prefer ``core.apps.evaluation.rag_diagnosis`` (F2-32)."""

from core.apps.evaluation import rag_diagnosis as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
