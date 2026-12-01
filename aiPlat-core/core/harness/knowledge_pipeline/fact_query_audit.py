"""Compat shim — prefer ``core.apps.evaluation.fact_query_audit`` (F2-57)."""

from core.apps.evaluation import fact_query_audit as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
