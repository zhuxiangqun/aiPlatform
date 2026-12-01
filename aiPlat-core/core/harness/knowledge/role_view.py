"""Compat shim — prefer ``core.apps.evaluation.role_view`` (F2-141)."""

from core.apps.evaluation import role_view as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
