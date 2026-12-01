"""Compat shim — prefer ``core.apps.evaluation.lv4_false_positive_gate`` (F2-52)."""

from core.apps.evaluation import lv4_false_positive_gate as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
