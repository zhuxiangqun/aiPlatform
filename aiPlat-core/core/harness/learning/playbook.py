"""Compat shim — prefer ``core.apps.learning.playbook`` (F2-42)."""

from core.apps.learning import playbook as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
