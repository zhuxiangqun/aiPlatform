"""Compat shim — prefer ``core.apps.learning.tool_drift_detector`` (F2-45)."""

from core.apps.learning import tool_drift_detector as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
