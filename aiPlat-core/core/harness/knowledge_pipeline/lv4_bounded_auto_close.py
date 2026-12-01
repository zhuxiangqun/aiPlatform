"""Compat shim — prefer ``core.apps.evaluation.lv4_bounded_auto_close`` (F2-52)."""

from core.apps.evaluation import lv4_bounded_auto_close as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
