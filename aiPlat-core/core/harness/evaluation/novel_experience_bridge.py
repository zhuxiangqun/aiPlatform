"""Compat shim — prefer ``core.apps.evaluation.novel_experience_bridge`` (F2-40)."""

from core.apps.evaluation import novel_experience_bridge as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
