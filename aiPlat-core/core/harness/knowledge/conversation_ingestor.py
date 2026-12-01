"""Compat shim — prefer ``core.apps.evaluation.conversation_ingestor`` (F2-143)."""

from core.apps.evaluation import conversation_ingestor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
