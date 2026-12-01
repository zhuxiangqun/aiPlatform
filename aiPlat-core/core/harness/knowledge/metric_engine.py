"""Compat shim — prefer ``core.apps.evaluation.metric_engine`` (F2-148)."""

from core.apps.evaluation import metric_engine as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
