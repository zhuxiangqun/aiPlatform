"""Compat shim — prefer ``core.apps.evaluation.term_resolver`` (F2-142)."""

from core.apps.evaluation import term_resolver as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
