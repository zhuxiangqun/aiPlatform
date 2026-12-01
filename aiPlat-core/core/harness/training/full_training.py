"""Compat shim — prefer ``core.apps.finetune.full_training`` (F2-47)."""

from core.apps.finetune import full_training as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
