"""Compat shim — prefer ``core.apps.evaluation.self_review`` (F2-29)."""

from core.apps.evaluation import self_review as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
