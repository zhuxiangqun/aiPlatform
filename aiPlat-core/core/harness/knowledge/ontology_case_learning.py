"""Compat shim — prefer ``core.apps.evaluation.ontology_case_learning`` (F2-159)."""

from core.apps.evaluation import ontology_case_learning as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
