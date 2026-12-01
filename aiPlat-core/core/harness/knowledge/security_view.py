"""Compat shim — prefer ``core.apps.evaluation.security_view`` (F2-155)."""

from core.apps.evaluation import security_view as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
