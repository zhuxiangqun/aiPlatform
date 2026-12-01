"""Compat shim — prefer ``core.apps.learning.kpi_tracker`` (F2-44)."""

from core.apps.learning import kpi_tracker as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
