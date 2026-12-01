"""Compat shim — prefer ``core.apps.evaluation.online_sample`` (F2-40)."""

from core.apps.evaluation import online_sample as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
