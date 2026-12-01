"""Compat shim — prefer ``core.apps.learning.learning_ontology`` (F2-163)."""

from core.apps.learning import learning_ontology as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
