"""Compat shim — prefer ``core.apps.learning.cmm_graduation`` (F2-46)."""

from core.apps.learning import cmm_graduation as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
