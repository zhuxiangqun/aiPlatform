"""Compat shim — prefer ``core.apps.evaluation.process_orchestrator`` (F2-167)."""

from core.apps.evaluation import process_orchestrator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
