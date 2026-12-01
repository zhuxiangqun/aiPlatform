"""Compat shim — prefer ``core.apps.evaluation.ontology_validator`` (F2-158)."""

from core.apps.evaluation import ontology_validator as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
