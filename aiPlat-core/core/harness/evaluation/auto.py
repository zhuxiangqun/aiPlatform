"""Compat shim — prefer ``core.apps.evaluation.auto`` (F2-36)."""

from core.apps.evaluation import auto as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
