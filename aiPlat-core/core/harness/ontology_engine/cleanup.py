"""Compat shim — prefer ``core.apps.evaluation.cleanup`` (F2-100)."""

from core.apps.evaluation import cleanup as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
