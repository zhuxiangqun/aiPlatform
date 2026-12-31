#!/usr/bin/env python3
"""D1：session_id vs run_id（OS Envelope 关键路径）。

断言 ``_os_envelope_generate_kwargs`` 可导入且返回 ``session_id`` 键；
复用说明见 ``check_os_envelope_bypass``（本探针不扫全 apps，避免误报）。
"""

from __future__ import annotations

import argparse
import ast
import re
import sys
from pathlib import Path
from typing import List, Optional

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from contract_probes.common import ROOT, emit  # noqa: E402

_INFERENCE = (
    ROOT
    / "aiPlat-core"
    / "core"
    / "harness"
    / "execution"
    / "loop"
    / "inference.py"
)


def check(*, strict: bool = False) -> int:
    """检查信封 kwargs 结构锚点。

    Args:
        strict: 失败是否 exit 1。
    """
    errors: List[str] = []
    if not _INFERENCE.is_file():
        errors.append("inference.py missing")
        _, code = emit("probe_session_vs_run", errors, strict=strict)
        return code
    try:
        tree = ast.parse(_INFERENCE.read_text(encoding="utf-8"))
    except SyntaxError as e:
        errors.append(f"parse failed: {e}")
        _, code = emit("probe_session_vs_run", errors, strict=strict)
        return code

    found = False
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name == "_os_envelope_generate_kwargs":
            found = True
            # 返回 dict 必须含 session_id 字面量键
            src = ast.get_source_segment(
                _INFERENCE.read_text(encoding="utf-8"), node
            ) or ""
            if '"session_id"' not in src and "'session_id'" not in src:
                errors.append("envelope kwargs must include session_id key")
            if "run_id" in src and _re_bad(src):
                errors.append("envelope must not bind session_id to run_id")
            break
    if not found:
        errors.append("_os_envelope_generate_kwargs not defined at module level")
    _, code = emit("probe_session_vs_run", errors, strict=strict)
    return code


def _re_bad(src: str) -> bool:
    """源码是否把 run_id 写进 session_id。

    Args:
        src: 函数源码片段。
    """
    return bool(
        re.search(
            r"""["']session_id["']\s*:\s*[^\n]*run_id""",
            src,
        )
    )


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
