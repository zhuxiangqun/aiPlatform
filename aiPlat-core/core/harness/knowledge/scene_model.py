"""Compat shim — prefer ``core.apps.evaluation.scene_model`` (F2-166)."""

from core.apps.evaluation import scene_model as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
