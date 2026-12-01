"""Compat shim — prefer ``core.apps.evaluation.unified_audit_view`` (F2-58)."""

from core.apps.evaluation import unified_audit_view as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
