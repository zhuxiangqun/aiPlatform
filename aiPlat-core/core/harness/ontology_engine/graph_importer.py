"""Compat shim — prefer ``core.apps.evaluation.graph_importer`` (F2-99)."""

from core.apps.evaluation import graph_importer as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
