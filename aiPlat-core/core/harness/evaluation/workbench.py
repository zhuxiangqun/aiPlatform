"""Compat shim — prefer ``core.apps.evaluation.workbench`` (F2-36)."""

from core.apps.evaluation import workbench as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
