"""Compat shim — prefer ``core.apps.learning.agent_specialization`` (F2-46)."""

from core.apps.learning import agent_specialization as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
