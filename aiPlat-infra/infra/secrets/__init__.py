"""infra.secrets — Secret Handle / vault proxy surface (Phase D-vault)."""

from infra.secrets.handle import (
    SecretRef,
    clear_secret_resolver,
    parse_secret_ref,
    register_secret_resolver,
    resolve_secret_ref,
)
from infra.secrets.git_remote import (
    credential_file_basenames,
    inject_git_remote_url,
    is_token_bearing_url,
    prepare_git_remote,
    redact_git_remote_url,
)
from infra.secrets.egress_proxy import (
    EgressDecision,
    build_proxied_auth_headers,
    classify_egress,
    egress_proxy_required,
    get_egress_proxy_url,
    plan_proxied_egress,
)
from infra.secrets.egress_forwarder import (
    EgressForwarderMin,
    ensure_self_signed_pair,
    execute_proxied_http_get,
    start_egress_forwarder_daemon,
    start_egress_forwarder_min,
    stop_egress_forwarder_daemon,
)

__all__ = [
    "SecretRef",
    "parse_secret_ref",
    "register_secret_resolver",
    "resolve_secret_ref",
    "clear_secret_resolver",
    "inject_git_remote_url",
    "redact_git_remote_url",
    "prepare_git_remote",
    "is_token_bearing_url",
    "credential_file_basenames",
    "EgressDecision",
    "classify_egress",
    "plan_proxied_egress",
    "build_proxied_auth_headers",
    "get_egress_proxy_url",
    "egress_proxy_required",
    "EgressForwarderMin",
    "ensure_self_signed_pair",
    "start_egress_forwarder_min",
    "start_egress_forwarder_daemon",
    "stop_egress_forwarder_daemon",
    "execute_proxied_http_get",
]
