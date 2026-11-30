"""Compat shim — prefer ``core.apps.evaluation.evidence_diff`` (F2-37)."""

from core.apps.evaluation import evidence_diff as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
