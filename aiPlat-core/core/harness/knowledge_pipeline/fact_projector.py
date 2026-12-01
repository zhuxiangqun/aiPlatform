"""Compat shim — prefer ``core.apps.evaluation.fact_projector`` (F2-73)."""

from core.apps.evaluation import fact_projector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
