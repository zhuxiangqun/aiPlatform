"""Compat shim — prefer ``core.apps.evaluation.knowledge_roi`` (F2-130)."""

from core.apps.evaluation import knowledge_roi as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
