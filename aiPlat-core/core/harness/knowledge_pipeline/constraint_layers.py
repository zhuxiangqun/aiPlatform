"""Compat shim — prefer ``core.apps.evaluation.constraint_layers`` (F2-60)."""

from core.apps.evaluation import constraint_layers as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
