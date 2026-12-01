"""Compat shim — prefer ``core.apps.learning.skill_evolver`` (F2-42)."""

from core.apps.learning import skill_evolver as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
