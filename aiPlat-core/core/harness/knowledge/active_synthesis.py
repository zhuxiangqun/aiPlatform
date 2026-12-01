"""Compat shim — prefer ``core.apps.evaluation.active_synthesis`` (F2-118)."""

from core.apps.evaluation import active_synthesis as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
