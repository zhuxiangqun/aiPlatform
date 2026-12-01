"""Compat shim — prefer ``core.apps.evaluation.skill_exporter`` (F2-40)."""

from core.apps.evaluation import skill_exporter as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
