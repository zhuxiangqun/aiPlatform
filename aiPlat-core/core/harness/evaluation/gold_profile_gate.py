"""Compat shim — prefer ``core.apps.evaluation.gold_profile_gate`` (F2-31)."""

from core.apps.evaluation import gold_profile_gate as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
