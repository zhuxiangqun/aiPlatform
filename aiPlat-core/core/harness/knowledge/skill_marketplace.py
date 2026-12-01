"""Compat shim — prefer ``core.apps.learning.skill_marketplace`` (F2-136)."""

from core.apps.learning import skill_marketplace as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
