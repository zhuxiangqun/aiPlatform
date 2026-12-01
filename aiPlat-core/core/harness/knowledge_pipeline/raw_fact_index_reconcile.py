"""Compat shim — prefer ``core.apps.evaluation.raw_fact_index_reconcile`` (F2-56)."""

from core.apps.evaluation import raw_fact_index_reconcile as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
