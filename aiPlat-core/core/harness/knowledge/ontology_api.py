"""Compat shim — prefer ``core.apps.evaluation.ontology_api`` (F2-140)."""

from core.apps.evaluation import ontology_api as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
