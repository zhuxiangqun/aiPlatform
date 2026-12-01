"""Compat shim — prefer ``core.apps.finetune.auto_trigger`` (F2-47)."""

from core.apps.finetune import auto_trigger as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
