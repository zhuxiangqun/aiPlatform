"""Compat shim — prefer ``core.apps.evaluation.resolver`` (F2-75)."""

from core.apps.evaluation import resolver as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
