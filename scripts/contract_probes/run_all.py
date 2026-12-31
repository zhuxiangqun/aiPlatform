#!/usr/bin/env python3
"""运行全部 D1 契约语义探针。

默认 WARNING（有错仍 exit 0）；``--strict`` 或
``AIPLAT_CONTRACT_PROBES_STRICT=1`` → 硬拦。
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import List, Optional

_HERE = Path(__file__).resolve().parent
_SCRIPTS = _HERE.parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))

from contract_probes import (  # noqa: E402
    probe_auth_passthrough,
    probe_core_facade_only,
    probe_run_id_semantics,
    probe_session_vs_run,
)

PROBES = (
    ("probe_run_id_semantics", probe_run_id_semantics.check),
    ("probe_auth_passthrough", probe_auth_passthrough.check),
    ("probe_core_facade_only", probe_core_facade_only.check),
    ("probe_session_vs_run", probe_session_vs_run.check),
)


def check(*, strict: bool = False) -> int:
    """串行跑全部探针。

    Args:
        strict: 任一失败 → exit 1。
    """
    worst = 0
    for name, fn in PROBES:
        print(f"--- {name} ---")
        rc = int(fn(strict=strict))
        if rc != 0:
            worst = 1
    if worst == 0:
        print(f"OK contract_probes (n={len(PROBES)} strict={strict})")
    return worst


def main(argv: Optional[List[str]] = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    env_strict = os.environ.get("AIPLAT_CONTRACT_PROBES_STRICT", "").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )
    return check(strict=bool(args.strict) or env_strict)


if __name__ == "__main__":
    sys.exit(main())
