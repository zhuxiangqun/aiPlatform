"""Compat shim — prefer ``core.apps.evaluation.provenance`` (F2-169)."""

from core.apps.evaluation import provenance as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
