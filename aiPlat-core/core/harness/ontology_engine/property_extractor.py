"""Compat shim — prefer ``core.apps.evaluation.property_extractor`` (F2-97)."""

from core.apps.evaluation import property_extractor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
