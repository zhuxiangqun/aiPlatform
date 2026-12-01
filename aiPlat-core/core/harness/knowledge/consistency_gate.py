"""Compat shim — prefer ``core.apps.evaluation.consistency_gate`` (F2-124)."""

from core.apps.evaluation import consistency_gate as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
