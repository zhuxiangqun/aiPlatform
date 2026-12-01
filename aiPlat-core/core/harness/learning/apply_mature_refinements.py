"""Compat shim — prefer ``core.apps.learning.apply_mature_refinements`` (F2-43)."""

from core.apps.learning import apply_mature_refinements as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
