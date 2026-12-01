"""Compat shim — prefer ``core.apps.evaluation.rule_auditor`` (F2-123)."""

from core.apps.evaluation import rule_auditor as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
