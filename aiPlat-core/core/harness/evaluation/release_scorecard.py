"""Compat shim — prefer ``core.apps.evaluation.release_scorecard`` (F2-36)."""

from core.apps.evaluation import release_scorecard as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
