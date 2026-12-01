"""Compat shim — prefer ``core.apps.learning.skill_curator`` (F2-137)."""

from core.apps.learning import skill_curator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
