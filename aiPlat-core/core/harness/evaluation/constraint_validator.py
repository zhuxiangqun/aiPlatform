"""Compat shim — prefer ``core.apps.evaluation.constraint_validator`` (F2-38)."""

from core.apps.evaluation import constraint_validator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
