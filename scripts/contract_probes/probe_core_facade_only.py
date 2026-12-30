#!/usr/bin/env python3
"""D1：platform 禁直导 core.harness / 直构 PipelineEngine。

复用 ``scripts/check_platform_corefacade.py`` 的扫描函数，不平行实现规则。
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path
from typing import List, Optional

_SCRIPTS = Path(__file__).resolve().parents[1]
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from contract_probes.common import emit  # noqa: E402


def _load_facade_check():
    path = _SCRIPTS / "check_platform_corefacade.py"
    spec = importlib.util.spec_from_file_location("check_platform_corefacade", path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(*, strict: bool = False) -> int:
    """委托 platform CoreFacade 扫描。

    Args:
        strict: 失败是否 exit 1。
    """
    mod = _load_facade_check()
    errors: List[str] = []
    for p in mod.iter_platform_py():
        for ln, kind, snippet in mod.scan_file(p):
            errors.append(f"{mod._rel(p)}:{ln}: {kind}: {snippet}")
    _, code = emit("probe_core_facade_only", errors, strict=strict)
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
