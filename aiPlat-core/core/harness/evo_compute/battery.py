"""Compat shim — prefer ``core.apps.evaluation.evo_compute_battery`` (F2-88)."""

from core.apps.evaluation import evo_compute_battery as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
