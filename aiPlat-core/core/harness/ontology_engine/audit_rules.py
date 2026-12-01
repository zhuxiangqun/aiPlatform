"""Compat shim — prefer ``core.apps.evaluation.audit_rules`` (F2-94)."""

from core.apps.evaluation import audit_rules as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
