"""Compat shim — prefer ``core.apps.evaluation.ab_optimizer`` (F2-39)."""

from core.apps.evaluation import ab_optimizer as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
