"""Compat shim — prefer ``core.apps.evaluation.datasource_status`` (F2-101)."""

from core.apps.evaluation import datasource_status as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
