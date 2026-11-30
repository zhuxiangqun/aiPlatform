"""Compat shim — prefer ``core.apps.evaluation.dimensions`` (F2-35)."""

from core.apps.evaluation import dimensions as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
