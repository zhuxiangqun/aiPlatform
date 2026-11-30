"""Compat shim — prefer ``core.apps.evaluation.rag_evaluator`` (F2-27)."""

from core.apps.evaluation import rag_evaluator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
