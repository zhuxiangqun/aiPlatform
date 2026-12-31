#!/usr/bin/env python3
"""D1：鉴权透传 header 集合 vs golden。

断言：规范与 platform 入口仍包含 golden 中的 ``X-AIPLAT-*`` 头名。
首期只做存在性/集合比对，不做全链路动态注入证明。
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import List, Optional, Set

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from contract_probes.common import ROOT, emit, load_golden  # noqa: E402

_DEFAULT_HEADERS = (
    "X-AIPLAT-REQUEST-ID",
    "X-AIPLAT-TENANT-ID",
    "X-AIPLAT-ACTOR-ID",
)
_DEFAULT_DOC = "docs/standards/规范-platform-鉴权与身份透传.md"
_DEFAULT_CODE = (
    "aiPlat-platform/api/rest/routes.py",
    "aiPlat-platform/api/routers/gateway.py",
)


def _collect_headers(paths: List[str]) -> Set[str]:
    """在给定源码路径中收集出现的 X-AIPLAT-* 头名。

    Args:
        paths: 相对仓库路径列表。
    """
    found: Set[str] = set()
    for rel in paths:
        p = ROOT / rel
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8")
        for h in (
            "X-AIPLAT-REQUEST-ID",
            "X-AIPLAT-TENANT-ID",
            "X-AIPLAT-ACTOR-ID",
            "X-AIPLAT-SCOPES",
            "X-AIPLAT-ACTOR-ROLE",
        ):
            if h in text:
                found.add(h)
    return found


def check(*, strict: bool = False) -> int:
    """执行鉴权透传探针。

    Args:
        strict: 失败是否 exit 1。
    """
    errors: List[str] = []
    cfg = load_golden().get("auth_passthrough") or {}
    required = list(cfg.get("required_headers") or _DEFAULT_HEADERS)
    doc = str(cfg.get("doc") or _DEFAULT_DOC)
    code_paths = list(cfg.get("code_paths") or _DEFAULT_CODE)

    doc_p = ROOT / doc
    if not doc_p.is_file():
        errors.append(f"auth doc missing: {doc}")
    else:
        doc_text = doc_p.read_text(encoding="utf-8")
        for h in required:
            if h not in doc_text:
                errors.append(f"doc {doc} missing header {h}")

    for rel in code_paths:
        if not (ROOT / rel).is_file():
            errors.append(f"code path missing: {rel}")

    live = _collect_headers(code_paths)
    missing = [h for h in required if h not in live]
    for h in missing:
        errors.append(f"platform code missing header string {h}")

    _, code = emit("probe_auth_passthrough", errors, strict=strict)
    return code


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    return check(strict=bool(args.strict))


if __name__ == "__main__":
    sys.exit(main())
