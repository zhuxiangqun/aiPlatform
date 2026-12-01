"""Compat shim — prefer ``core.apps.evaluation.relation_mapper`` (F2-97)."""

from core.apps.evaluation import relation_mapper as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
