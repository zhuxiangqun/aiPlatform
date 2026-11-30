"""Compat shim — prefer ``core.apps.evaluation.eval_protocol`` (F2-24)."""

from core.apps.evaluation import eval_protocol as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
