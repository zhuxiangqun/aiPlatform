#!/usr/bin/env python3
"""C4：security-review bot 不可用时的人工 fallback 门。

当 ``AIPLAT_SECURITY_BOT_UNAVAILABLE=1``（或 CI 注入）时：
- 要求环境提供 ``AIPLAT_SECURITY_REVIEW_LABEL_PRESENT=1``（PR 已打
  ``security-review`` label），否则 WARNING（默认）/ ``--strict`` ERROR。

Bot 可用时本检查直接 OK（不挡合入）。
记录建议写入 PR 评论或 break_glass follow_up。
"""

from __future__ import annotations

import argparse
import os
import sys
from typing import List, Optional


def bot_unavailable() -> bool:
    """是否宣称 bot 不可用。"""
    return os.environ.get("AIPLAT_SECURITY_BOT_UNAVAILABLE", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


def label_present() -> bool:
    """PR 是否已有 security-review label（由 CI 注入）。"""
    return os.environ.get(
        "AIPLAT_SECURITY_REVIEW_LABEL_PRESENT", ""
    ).strip().lower() in ("1", "true", "yes", "on")


def check(*, strict: bool = False, warn_only: bool = False) -> int:
    """C4 fallback 检查。

    Args:
        strict: 缺 label → ERROR。
        warn_only: 永不 exit 1。
    """
    if not bot_unavailable():
        print("OK security-review fallback (bot available / flag unset)")
        return 0
    if label_present():
        print("OK security-review fallback (label present while bot unavailable)")
        return 0
    msg = (
        "security bot unavailable but PR missing security-review label; "
        "add label + human review note (C4)"
    )
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    if strict:
        print(f"ERROR: {msg}")
        return 1
    print(f"WARNING: {msg} (set --strict / AIPLAT_SECURITY_REVIEW_STRICT=1 to hard-fail)")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--warn-only", action="store_true")
    args = ap.parse_args(argv)
    env_strict = os.environ.get("AIPLAT_SECURITY_REVIEW_STRICT", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    return check(
        strict=bool(args.strict) or env_strict,
        warn_only=bool(args.warn_only),
    )


if __name__ == "__main__":
    sys.exit(main())
