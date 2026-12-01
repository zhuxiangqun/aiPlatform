"""Compat shim — prefer ``core.apps.evaluation.mapping_validator`` (F2-126)."""

from core.apps.evaluation import mapping_validator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
