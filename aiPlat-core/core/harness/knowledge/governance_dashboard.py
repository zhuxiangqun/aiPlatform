"""Compat shim — prefer ``core.apps.evaluation.governance_dashboard`` (F2-120)."""

from core.apps.evaluation import governance_dashboard as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
