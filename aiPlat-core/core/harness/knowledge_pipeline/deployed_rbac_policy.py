"""Compat shim — prefer ``core.apps.evaluation.deployed_rbac_policy`` (F2-61)."""

from core.apps.evaluation import deployed_rbac_policy as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
