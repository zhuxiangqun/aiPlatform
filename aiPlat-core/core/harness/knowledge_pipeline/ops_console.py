"""Compat shim — prefer ``core.apps.evaluation.ops_console`` (F2-54)."""

from core.apps.evaluation import ops_console as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
