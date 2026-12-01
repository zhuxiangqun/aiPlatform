"""Compat shim — prefer ``core.apps.evaluation.staleness_monitor`` (F2-111)."""

from core.apps.evaluation import staleness_monitor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
