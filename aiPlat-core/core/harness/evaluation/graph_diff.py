"""Compat shim — prefer ``core.apps.evaluation.graph_diff`` (F2-39)."""

from core.apps.evaluation import graph_diff as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
