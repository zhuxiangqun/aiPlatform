"""Compat shim — prefer ``core.apps.evaluation.system_evolver`` (F2-162)."""

from core.apps.evaluation import system_evolver as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
