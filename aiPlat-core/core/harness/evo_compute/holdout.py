"""Compat shim — prefer ``core.apps.evaluation.evo_compute_holdout`` (F2-86)."""

from core.apps.evaluation import evo_compute_holdout as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
