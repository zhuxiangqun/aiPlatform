"""Compat shim — prefer ``core.apps.evaluation.link_traverse`` (F2-72)."""

from core.apps.evaluation import link_traverse as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
