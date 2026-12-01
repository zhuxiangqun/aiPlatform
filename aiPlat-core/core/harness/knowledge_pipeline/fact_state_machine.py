"""Compat shim — prefer ``core.apps.evaluation.fact_state_machine`` (F2-59)."""

from core.apps.evaluation import fact_state_machine as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
