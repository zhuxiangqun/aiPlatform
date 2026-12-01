"""Compat shim — prefer ``core.apps.evaluation.code_entropy_detector`` (F2-153)."""

from core.apps.evaluation import code_entropy_detector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
