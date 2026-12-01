"""Compat shim — prefer ``core.apps.evaluation.scoring_engine`` (F2-149)."""

from core.apps.evaluation import scoring_engine as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
