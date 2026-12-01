"""Compat shim — prefer ``core.apps.learning.learning_assessment`` (F2-135)."""

from core.apps.learning import learning_assessment as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
