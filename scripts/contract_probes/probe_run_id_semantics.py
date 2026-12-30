#!/usr/bin/env python3
"""D1：run_id / session_id 语义探针。

断言：
1. ``_os_envelope_generate_kwargs`` 从 ``state.context['session_id']`` 取会话键，
   源码不得把 ``run_id`` / ``trace.run_id`` 赋给 ``session_id``。
2. golden 锚点文件存在（防删路径）。

非目标：不全仓 AST 扫所有 ``session_id=``（易误报）；只钉 ReAct→信封关键路径。
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import List, Optional

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from contract_probes.common import ROOT, emit, load_golden  # noqa: E402

_INFERENCE = (
    ROOT
    / "aiPlat-core"
    / "core"
    / "harness"
    / "execution"
    / "loop"
    / "inference.py"
)
_BAD_SESSION = re.compile(
    r"""session_id\s*=\s*.*(?:trace\.run_id|context\.get\(\s*["']_?run_id["']"""
    r"""|context\.get\(\s*["']run_id["'])""",
    re.I,
)
_GOOD_GET = re.compile(
    r"""context\.get\(\s*["']session_id["']\)""",
)


def check(*, strict: bool = False) -> int:
    """执行 run_id 语义探针。

    Args:
        strict: 失败是否 exit 1。
    """
    errors: List[str] = []
    golden = load_golden()
    anchors = list((golden.get("run_id_semantics") or {}).get("anchor_files") or [])
    if not anchors:
        anchors = [str(_INFERENCE.relative_to(ROOT))]
    for rel in anchors:
        p = ROOT / rel
        if not p.is_file():
            errors.append(f"anchor missing: {rel}")
            continue
        text = p.read_text(encoding="utf-8")
        if "_os_envelope_generate_kwargs" not in text:
            errors.append(f"{rel}: missing _os_envelope_generate_kwargs")
        if not _GOOD_GET.search(text):
            errors.append(f"{rel}: must read context.get('session_id') for envelope")
        # 仅在信封函数体附近粗检：从 def 到下一顶层 def
        m = re.search(
            r"def _os_envelope_generate_kwargs\([\s\S]*?(?=\n(?:async )?def |\nclass |\Z)",
            text,
        )
        body = m.group(0) if m else text
        if _BAD_SESSION.search(body):
            errors.append(
                f"{rel}: _os_envelope_generate_kwargs must not set session_id from run_id"
            )
        if "run_id" in body and "session_id" in body:
            # 允许 docstring 提到 run_id；禁止把 run_id 写入 out["session_id"]
            if re.search(
                r"""["']session_id["']\s*:\s*.*run_id""",
                body,
            ):
                errors.append(
                    f"{rel}: out['session_id'] must not be sourced from run_id"
                )
    _, code = emit("probe_run_id_semantics", errors, strict=strict)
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
