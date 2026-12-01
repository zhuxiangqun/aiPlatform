"""Compat shim — prefer ``core.apps.evaluation.adoption_metrics`` (F2-38)."""

from core.apps.evaluation import adoption_metrics as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
