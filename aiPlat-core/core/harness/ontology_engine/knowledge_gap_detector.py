"""Compat shim — prefer ``core.apps.evaluation.knowledge_gap_detector`` (F2-92)."""

from core.apps.evaluation import knowledge_gap_detector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
