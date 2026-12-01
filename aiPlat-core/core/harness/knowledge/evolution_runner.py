"""Compat shim — prefer ``core.apps.evaluation.evolution_runner`` (F2-151)."""

from core.apps.evaluation import evolution_runner as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
