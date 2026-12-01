"""Compat shim — prefer ``core.apps.evaluation.governance_pipeline`` (F2-121)."""

from core.apps.evaluation import governance_pipeline as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
