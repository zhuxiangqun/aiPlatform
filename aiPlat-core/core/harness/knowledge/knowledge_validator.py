"""Compat shim — prefer ``core.apps.evaluation.knowledge_validator`` (F2-157)."""

from core.apps.evaluation import knowledge_validator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
