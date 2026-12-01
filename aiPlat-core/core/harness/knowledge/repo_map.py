"""Compat shim — prefer ``core.apps.evaluation.repo_map`` (F2-154)."""

from core.apps.evaluation import repo_map as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
