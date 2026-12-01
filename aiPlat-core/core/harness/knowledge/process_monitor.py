"""Compat shim — prefer ``core.apps.evaluation.process_monitor`` (F2-147)."""

from core.apps.evaluation import process_monitor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
