"""Compat shim — prefer ``core.apps.evaluation.coverage_gate`` (F2-37)."""

from core.apps.evaluation import coverage_gate as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
