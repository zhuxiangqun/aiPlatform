"""Compat shim — prefer ``core.apps.finetune.trajectory_scorer`` (F2-47)."""

from core.apps.finetune import trajectory_scorer as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
