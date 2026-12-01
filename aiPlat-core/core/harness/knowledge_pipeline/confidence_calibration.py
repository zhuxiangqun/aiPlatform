"""Compat shim — prefer ``core.apps.evaluation.confidence_calibration`` (F2-50)."""

from core.apps.evaluation import confidence_calibration as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
