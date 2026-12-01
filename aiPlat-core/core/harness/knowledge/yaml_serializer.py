"""Compat shim — prefer ``core.apps.evaluation.yaml_serializer`` (F2-138)."""

from core.apps.evaluation import yaml_serializer as _src

globals().update({n: getattr(_src, n) for n in dir(_src) if not n.startswith("__")})
