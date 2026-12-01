"""Compat shim — prefer ``core.apps.evaluation.adversarial_test_suite`` (F2-39)."""

from core.apps.evaluation import adversarial_test_suite as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
