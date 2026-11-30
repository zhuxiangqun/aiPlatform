"""Compat shim — prefer ``core.apps.evaluation.rag_diagnostics_collector`` (F2-30)."""

from core.apps.evaluation import rag_diagnostics_collector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
