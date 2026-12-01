"""Compat shim — prefer ``core.apps.evaluation.rule_prompt`` (F2-96)."""

from core.apps.evaluation import rule_prompt as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
