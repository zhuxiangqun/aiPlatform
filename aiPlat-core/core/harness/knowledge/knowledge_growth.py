"""Compat shim — prefer ``core.apps.evaluation.knowledge_growth`` (F2-131)."""

from core.apps.evaluation import knowledge_growth as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
