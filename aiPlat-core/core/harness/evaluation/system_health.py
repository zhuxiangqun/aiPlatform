"""Compat shim — prefer ``core.apps.evaluation.system_health`` (F2-33)."""

from core.apps.evaluation import system_health as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
