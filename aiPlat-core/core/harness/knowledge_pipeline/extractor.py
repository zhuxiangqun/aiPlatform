"""Compat shim — prefer ``core.apps.evaluation.extractor`` (F2-74)."""

from core.apps.evaluation import extractor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
