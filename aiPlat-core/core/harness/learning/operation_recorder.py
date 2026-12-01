"""Compat shim — prefer ``core.apps.learning.operation_recorder`` (F2-44)."""

from core.apps.learning import operation_recorder as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
