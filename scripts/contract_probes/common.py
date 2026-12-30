"""契约探针公共工具。"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

import yaml

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "scripts" / "baselines" / "contract_probes_golden.yaml"


def load_golden() -> Dict[str, Any]:
    """读取 golden 配置。

    Returns:
        YAML 根对象；缺失时返回空 dict。
    """
    if not GOLDEN.is_file():
        return {}
    data = yaml.safe_load(GOLDEN.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {}


def emit(
    name: str,
    errors: List[str],
    *,
    strict: bool,
) -> Tuple[str, int]:
    """打印探针结果并返回 (status, exit_code)。

    Args:
        name: 探针 id。
        errors: 错误文案列表。
        strict: True 时有错 → exit 1。
    """
    if not errors:
        print(f"OK {name}")
        return "ok", 0
    prefix = "ERROR" if strict else "WARNING"
    for e in errors:
        print(f"{prefix}: {name}: {e}")
    print(
        f"{prefix}: {name} failed ({len(errors)}); "
        "see scripts/baselines/contract_probes_golden.yaml"
    )
    return ("error" if strict else "warning"), (1 if strict else 0)
