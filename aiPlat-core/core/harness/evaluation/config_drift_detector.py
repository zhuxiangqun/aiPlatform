"""Compat shim — prefer ``core.apps.evaluation.config_drift_detector`` (F2-34)."""

from core.apps.evaluation import config_drift_detector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
