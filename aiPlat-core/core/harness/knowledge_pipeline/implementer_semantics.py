"""Compat shim — prefer ``core.apps.evaluation.implementer_semantics`` (F2-65)."""

from core.apps.evaluation import implementer_semantics as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
