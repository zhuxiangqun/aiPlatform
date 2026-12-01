"""Compat shim — prefer ``core.apps.evaluation.path_planner`` (F2-146)."""

from core.apps.evaluation import path_planner as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
