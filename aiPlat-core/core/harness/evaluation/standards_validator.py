"""Compat shim — prefer ``core.apps.evaluation.standards_validator`` (F2-37)."""

from core.apps.evaluation import standards_validator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
