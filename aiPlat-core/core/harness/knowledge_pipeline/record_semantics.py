"""Compat shim — prefer ``core.apps.evaluation.record_semantics`` (F2-66)."""

from core.apps.evaluation import record_semantics as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
