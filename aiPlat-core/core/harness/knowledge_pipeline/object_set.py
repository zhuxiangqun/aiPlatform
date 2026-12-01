"""Compat shim — prefer ``core.apps.evaluation.object_set`` (F2-67)."""

from core.apps.evaluation import object_set as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
