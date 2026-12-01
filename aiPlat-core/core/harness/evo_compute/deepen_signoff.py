"""Compat shim — prefer ``core.apps.evaluation.evo_compute_deepen_signoff`` (F2-82)."""

from core.apps.evaluation import evo_compute_deepen_signoff as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
