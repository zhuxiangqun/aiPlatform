"""Compat shim — prefer ``core.apps.evaluation.sdk_generator`` (F2-71)."""

from core.apps.evaluation import sdk_generator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
