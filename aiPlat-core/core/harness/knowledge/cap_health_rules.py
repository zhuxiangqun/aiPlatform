"""Compat shim — prefer ``core.apps.evaluation.cap_health_rules`` (F2-115)."""

from core.apps.evaluation import cap_health_rules as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
