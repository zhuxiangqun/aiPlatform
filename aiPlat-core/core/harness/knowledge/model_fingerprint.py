"""Compat shim — prefer ``core.apps.evaluation.model_fingerprint`` (F2-129)."""

from core.apps.evaluation import model_fingerprint as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
