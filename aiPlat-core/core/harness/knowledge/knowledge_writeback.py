"""Compat shim — prefer ``core.apps.evaluation.knowledge_writeback`` (F2-161)."""

from core.apps.evaluation import knowledge_writeback as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
