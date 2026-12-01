"""Compat shim — prefer ``core.apps.evaluation.candidate_pool`` (F2-119)."""

from core.apps.evaluation import candidate_pool as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
