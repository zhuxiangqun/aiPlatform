"""Secret Handle — tools hold refs; proxy resolves plaintext (D-vault-1).

Non-goals: CredentialPool; full Git/MCP egress proxy (D-vault-2/3).
Resolver is pluggable so core can bind SecretsManager without infra→core import.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Union

_Resolver = Callable[[str], Optional[str]]
_resolver: Optional[_Resolver] = None


@dataclass(frozen=True)
class SecretRef:
    """Opaque secret reference held by tools/MCP (never the plaintext).

    Args:
        name: secret name / key id in the vault store.
    """

    name: str

    def to_dict(self) -> Dict[str, str]:
        """Serialize as wire form ``{\"secret_ref\": name}``."""
        return {"secret_ref": self.name}


def register_secret_resolver(fn: _Resolver) -> None:
    """Register process-wide plaintext resolver (core wires SecretsManager).

    Args:
        fn: callable(name) -> plaintext or None.
    """
    global _resolver
    _resolver = fn


def clear_secret_resolver() -> None:
    """Clear resolver (tests)."""
    global _resolver
    _resolver = None


def parse_secret_ref(value: Any) -> Optional[SecretRef]:
    """Parse secret_ref from dict / ``secret_ref:NAME`` string.

    Args:
        value: tool arg value.

    Returns:
        SecretRef or None if not a ref form.
    """
    if isinstance(value, SecretRef):
        return value
    if isinstance(value, dict):
        name = value.get("secret_ref")
        if isinstance(name, str) and name.strip():
            return SecretRef(name=name.strip())
        return None
    if isinstance(value, str):
        s = value.strip()
        if s.lower().startswith("secret_ref:"):
            name = s.split(":", 1)[1].strip()
            if name:
                return SecretRef(name=name)
    return None


def resolve_secret_ref(ref: Union[SecretRef, str, Dict[str, Any]]) -> Optional[str]:
    """Resolve a secret_ref to plaintext via registered resolver.

    Args:
        ref: SecretRef, dict, or ``secret_ref:NAME`` string.

    Returns:
        Plaintext or None if missing / no resolver.

    Raises:
        RuntimeError: resolver not registered when ref is valid.
    """
    parsed = ref if isinstance(ref, SecretRef) else parse_secret_ref(ref)
    if parsed is None:
        return None
    if _resolver is None:
        raise RuntimeError(
            "secret resolver not registered (wire SecretsManager via "
            "infra.secrets.register_secret_resolver)"
        )
    return _resolver(parsed.name)
