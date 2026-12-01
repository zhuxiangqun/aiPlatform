"""Compat shim — prefer ``core.apps.evaluation.knowledge_gold_eval`` (F2-49)."""

from core.apps.evaluation import knowledge_gold_eval as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
