"""Compat shim — prefer ``core.apps.evaluation.scenario_selector`` (F2-122)."""

from core.apps.evaluation import scenario_selector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
