"""凭证隔离辅助（D-min）— env 消毒、敏感路径、出站敏感主机拒绝。

非目标：完整 vault / secret handle（属 D-vault）。
入口：``strip_credential_env``、``is_credential_host_path``、``reject_sensitive_egress``。
"""

from __future__ import annotations

import os
import re
from typing import Dict, Iterable, Mapping, Optional, Sequence, Tuple
from urllib.parse import urlparse

# D-min-1：沙箱 env 剥离前缀（覆盖 A2-11 三前缀 + 常见供应商）
CREDENTIAL_ENV_PREFIXES: Tuple[str, ...] = (
    "AIPLAT_LLM_",
    "OPENAI_",
    "ANTHROPIC_",
    "AZURE_OPENAI_",
    "AZURE_",
    "GOOGLE_API_",
    "GOOGLE_GENAI_",
    "GEMINI_",
    "DEEPSEEK_",
    "DASHSCOPE_",
    "QWEN_",
    "HF_",
    "HUGGINGFACE_",
    "HUGGING_FACE_",
    "COHERE_",
    "GROQ_",
    "MISTRAL_",
    "TOGETHER_",
    "FIREWORKS_",
    "AWS_SECRET_",
    "AWS_ACCESS_KEY",
    "AIPLAT_SECRET_",
    "AIPLAT_SECRETS_",
)

# 名称级模式：避免漏掉非前缀命名的密钥；不碰 AIPLAT_SANDBOX_* 控制面
_CREDENTIAL_NAME_RE = re.compile(
    r"(?:^|_)(API_KEY|SECRET_KEY|ACCESS_TOKEN|AUTH_TOKEN|PRIVATE_KEY)(?:$|_)",
    re.IGNORECASE,
)

# D-min-4：禁止作为沙箱挂载/工具写目标的凭据路径片段
CREDENTIAL_PATH_FRAGMENTS: Tuple[str, ...] = (
    "/.env",
    "/.env.local",
    "/.env.production",
    "/credentials.json",
    "/.aws/credentials",
    "/.aws/config",
    "/.config/gcloud",
    "/.ssh/",
    "/secrets.key",
    "/secrets.enc",
    "/.netrc",
    "/.git-credentials",
    "/git-credentials",
    "/.docker/config.json",
)

# D-min-5：应用层拒绝沙箱直连的敏感 API 主机（可经 env 追加）
_DEFAULT_SENSITIVE_HOSTS: Tuple[str, ...] = (
    "api.openai.com",
    "api.anthropic.com",
    "api.deepseek.com",
    "dashscope.aliyuncs.com",
    "generativelanguage.googleapis.com",
    "api.cohere.ai",
    "api.groq.com",
    "api.mistral.ai",
    "api.together.xyz",
    "api.fireworks.ai",
    "openai.azure.com",
)


def _production_profile() -> bool:
    return (os.environ.get("AIPLAT_PROFILE") or "").strip().lower() == "production"


def is_credential_env_name(name: str) -> bool:
    """判断环境变量名是否应按凭证剥离。

    Args:
        name: 环境变量名。
    """
    if not name:
        return False
    # 保留沙箱控制面
    if name.startswith("AIPLAT_SANDBOX_"):
        return False
    upper = name.upper()
    for prefix in CREDENTIAL_ENV_PREFIXES:
        if upper.startswith(prefix.upper()):
            return True
    return bool(_CREDENTIAL_NAME_RE.search(name))


def strip_credential_env(
    env: Optional[Mapping[str, str]] = None,
    *,
    extra_prefixes: Sequence[str] = (),
) -> Dict[str, str]:
    """从环境字典剥离凭证类键；默认基于 ``os.environ`` 拷贝。

    Args:
        env: 源环境；None 表示 ``os.environ``。
        extra_prefixes: 额外前缀（配置扩展，不硬编码业务角色）。
    """
    src: Mapping[str, str] = env if env is not None else os.environ
    out: Dict[str, str] = dict(src)
    extras = tuple(p for p in extra_prefixes if p)
    for k in list(out.keys()):
        drop = is_credential_env_name(k)
        if not drop and extras:
            ku = k.upper()
            drop = any(ku.startswith(p.upper()) for p in extras)
        if drop:
            del out[k]
    return out


def is_credential_host_path(path: str) -> bool:
    """路径是否命中常见凭据文件/目录片段。

    Args:
        path: 绝对或相对路径。
    """
    if not path:
        return False
    expanded = os.path.expanduser(path)
    norm = expanded.replace("\\", "/")
    # 相对名 .env
    base = os.path.basename(norm)
    if base in {
        ".env",
        ".env.local",
        ".env.production",
        ".netrc",
        ".git-credentials",
        "git-credentials",
        "credentials",
        "credentials.json",
    }:
        return True
    lower = norm.lower()
    for frag in CREDENTIAL_PATH_FRAGMENTS:
        if frag.lower() in lower:
            return True
    return False


def sensitive_egress_hosts() -> Tuple[str, ...]:
    """敏感出站主机列表（默认 + ``AIPLAT_SENSITIVE_EGRESS_HOSTS`` 逗号追加）。"""
    extra = (os.environ.get("AIPLAT_SENSITIVE_EGRESS_HOSTS") or "").strip()
    if not extra:
        return _DEFAULT_SENSITIVE_HOSTS
    more = tuple(h.strip().lower() for h in extra.split(",") if h.strip())
    return tuple(dict.fromkeys([*_DEFAULT_SENSITIVE_HOSTS, *more]))


def sensitive_egress_enforced() -> bool:
    """是否强制拒绝敏感 API 直连。

    默认开启；``AIPLAT_SENSITIVE_EGRESS=off`` 关闭（仅运维逃生）。
    """
    raw = (os.environ.get("AIPLAT_SENSITIVE_EGRESS") or "").strip().lower()
    if raw in {"off", "0", "false", "no", "disabled"}:
        return False
    if raw in {"on", "1", "true", "yes", "deny"}:
        return True
    # 默认：生产强制；开发也默认开（D-min 验收），用 off 显式关
    return True


def host_from_destination(dest: str) -> str:
    """从 url/host 字符串解析主机名。

    Args:
        dest: URL 或 host。
    """
    if not dest or not isinstance(dest, str):
        return ""
    dest = dest.strip()
    try:
        parsed = urlparse(dest if "://" in dest else "//" + dest)
        return (parsed.hostname or "").lower()
    except Exception:
        return dest.lower().split("/")[0].split(":")[0]


def is_sensitive_egress_host(host: str, hosts: Optional[Iterable[str]] = None) -> bool:
    """主机是否在敏感出站拒绝名单。

    Args:
        host: 主机名。
        hosts: 可选覆盖名单。
    """
    h = (host or "").lower().strip(".")
    if not h:
        return False
    allow = {x.lower().strip(".") for x in (hosts or sensitive_egress_hosts())}
    for w in allow:
        if h == w or h.endswith("." + w):
            return True
    return False


def reject_sensitive_egress(dest: str) -> Optional[str]:
    """若应对 dest 拒绝直连，返回拒绝原因；否则 None。

    Args:
        dest: URL / host。
    """
    if not sensitive_egress_enforced():
        return None
    host = host_from_destination(dest)
    if is_sensitive_egress_host(host):
        return f"REJECT: sensitive API egress to '{host}' blocked (D-min-5 app-layer proxy deny)"
    return None
