"""Compat shim — prefer ``core.apps.learning.feedback_radar`` (F2-44)."""

from core.apps.learning import feedback_radar as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
