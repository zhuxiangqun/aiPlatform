"""Compat shim — prefer ``core.apps.evaluation.web_result_quality`` (F2-152)."""

from core.apps.evaluation import web_result_quality as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
