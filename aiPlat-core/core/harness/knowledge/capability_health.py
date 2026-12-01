"""Compat shim — prefer ``core.apps.evaluation.capability_health`` (F2-116)."""

from core.apps.evaluation import capability_health as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
