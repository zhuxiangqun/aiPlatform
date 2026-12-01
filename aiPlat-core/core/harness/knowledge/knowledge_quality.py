"""Compat shim — prefer ``core.apps.evaluation.knowledge_quality`` (F2-133)."""

from core.apps.evaluation import knowledge_quality as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
