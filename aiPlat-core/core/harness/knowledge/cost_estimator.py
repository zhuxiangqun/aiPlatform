"""Compat shim — prefer ``core.apps.evaluation.cost_estimator`` (F2-132)."""

from core.apps.evaluation import cost_estimator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
