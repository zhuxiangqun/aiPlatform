"""Compat shim — prefer ``core.apps.evaluation.okf_exporter`` (F2-127)."""

from core.apps.evaluation import okf_exporter as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
