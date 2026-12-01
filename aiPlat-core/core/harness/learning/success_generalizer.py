"""Compat shim — prefer ``core.apps.learning.success_generalizer`` (F2-43)."""

from core.apps.learning import success_generalizer as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
