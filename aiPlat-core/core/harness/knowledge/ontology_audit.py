"""Compat shim — prefer ``core.apps.evaluation.ontology_audit`` (F2-108)."""

from core.apps.evaluation import ontology_audit as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
