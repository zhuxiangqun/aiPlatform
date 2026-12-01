"""Compat shim — prefer ``core.apps.evaluation.agent_config_diff`` (F2-38)."""

from core.apps.evaluation import agent_config_diff as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
