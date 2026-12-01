"""Compat shim — prefer ``core.apps.learning.learning_paths`` (F2-134)."""

from core.apps.learning import learning_paths as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
