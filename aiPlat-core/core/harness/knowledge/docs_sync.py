"""Compat shim — prefer ``core.apps.evaluation.docs_sync`` (F2-144)."""

from core.apps.evaluation import docs_sync as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
