"""Compat shim — prefer ``core.apps.evaluation.object_type_publish`` (F2-68)."""

from core.apps.evaluation import object_type_publish as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
