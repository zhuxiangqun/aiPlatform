"""Compat shim — prefer ``core.apps.evaluation.sla_monitor`` (F2-168)."""

from core.apps.evaluation import sla_monitor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
