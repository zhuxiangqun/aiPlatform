"""Compat shim — prefer ``core.apps.evaluation.auto_garden`` (F2-112)."""

from core.apps.evaluation import auto_garden as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
