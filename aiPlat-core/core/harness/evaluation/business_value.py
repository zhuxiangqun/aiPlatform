"""Compat shim — prefer ``core.apps.evaluation.business_value`` (F2-38)."""

from core.apps.evaluation import business_value as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
