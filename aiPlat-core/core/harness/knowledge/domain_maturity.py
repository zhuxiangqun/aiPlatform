"""Compat shim — prefer ``core.apps.evaluation.domain_maturity`` (F2-106)."""

from core.apps.evaluation import domain_maturity as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
