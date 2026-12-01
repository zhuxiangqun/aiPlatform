"""Compat shim — prefer ``core.apps.evaluation.triple_scanner`` (F2-102)."""

from core.apps.evaluation import triple_scanner as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
