"""Compat shim — prefer ``core.apps.evaluation.symbol_health`` (F2-170)."""

from core.apps.evaluation import symbol_health as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
