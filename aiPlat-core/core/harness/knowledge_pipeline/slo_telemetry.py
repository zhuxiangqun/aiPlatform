"""Compat shim — prefer ``core.apps.evaluation.slo_telemetry`` (F2-53)."""

from core.apps.evaluation import slo_telemetry as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
