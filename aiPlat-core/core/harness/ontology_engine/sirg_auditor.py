"""Compat shim — prefer ``core.apps.evaluation.sirg_auditor`` (F2-93)."""

from core.apps.evaluation import sirg_auditor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
