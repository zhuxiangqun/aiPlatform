"""Compat shim — prefer ``core.apps.learning.experience_vector`` (F2-43)."""

from core.apps.learning import experience_vector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
