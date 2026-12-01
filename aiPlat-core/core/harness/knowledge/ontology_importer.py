"""Compat shim — prefer ``core.apps.evaluation.ontology_importer`` (F2-139)."""

from core.apps.evaluation import ontology_importer as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
