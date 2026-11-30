"""Compat shim — prefer ``core.apps.evaluation.eval_metrics`` (F2-23)."""

from core.apps.evaluation import eval_metrics as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
