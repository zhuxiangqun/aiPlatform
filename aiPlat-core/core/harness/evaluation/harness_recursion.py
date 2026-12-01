"""Compat shim — prefer ``core.apps.evaluation.harness_recursion`` (F2-40)."""

from core.apps.evaluation import harness_recursion as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
