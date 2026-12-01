"""Compat shim — prefer ``core.apps.evaluation.knowledge_evolution_llm`` (F2-150)."""

from core.apps.evaluation import knowledge_evolution_llm as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
