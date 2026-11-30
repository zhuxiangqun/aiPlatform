"""Compat shim — prefer ``core.apps.evaluation.hallucination_tracker`` (F2-26)."""

from core.apps.evaluation import hallucination_tracker as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
