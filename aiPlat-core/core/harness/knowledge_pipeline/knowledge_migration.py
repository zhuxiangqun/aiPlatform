"""Compat shim — prefer ``core.apps.evaluation.knowledge_migration`` (F2-64)."""

from core.apps.evaluation import knowledge_migration as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
