"""Compat shim — prefer ``core.apps.evaluation.model_audit`` (F2-128)."""

from core.apps.evaluation import model_audit as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
