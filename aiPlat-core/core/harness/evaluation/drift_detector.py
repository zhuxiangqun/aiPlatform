"""Compat shim — prefer ``core.apps.evaluation.drift_detector`` (F2-39)."""

from core.apps.evaluation import drift_detector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
