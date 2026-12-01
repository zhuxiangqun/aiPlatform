"""Compat shim — prefer ``core.apps.evaluation.source_policy`` (F2-62)."""

from core.apps.evaluation import source_policy as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
