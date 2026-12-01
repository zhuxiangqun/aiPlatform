"""Compat shim — prefer ``core.apps.evaluation.conformance_pack`` (F2-51)."""

from core.apps.evaluation import conformance_pack as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
