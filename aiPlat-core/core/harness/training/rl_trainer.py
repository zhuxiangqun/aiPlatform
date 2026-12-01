"""Compat shim — prefer ``core.apps.finetune.rl_trainer`` (F2-47)."""

from core.apps.finetune import rl_trainer as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
