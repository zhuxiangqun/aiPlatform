"""Compat shim — prefer ``core.apps.evaluation.system_diagnostician`` (F2-117)."""

from core.apps.evaluation import system_diagnostician as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
