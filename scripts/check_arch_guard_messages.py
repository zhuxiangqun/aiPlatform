#!/usr/bin/env python3
"""arch_guard 规则 message 质量 ratchet（Lauren 第 4 刀）。

目标：新规则的 ``message`` 必须同时说清「禁止什么」和「应走哪条正确路径」，
避免 agent 只看到报错却用注释/补丁绕过。

质量门槛（须同时满足）：
  - message 长度 ≥ 40
  - 含指引词之一：应 / 走 / Use / via / CoreFacade / fix root / do not /
    改为 / 正确路径 / must use / must go / delegate / barrel / 粘贴

存量弱 message 进指纹基线；仅**新增**弱规则 id 失败。
过弱存量可渐进改好后 ``--rebuild`` 收紧。

用法::

  python3 scripts/check_arch_guard_messages.py --check
  python3 scripts/check_arch_guard_messages.py --rebuild
  python3 scripts/check_arch_guard_messages.py --self-test
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None  # type: ignore

WORKSPACE = Path(__file__).resolve().parent.parent
RULES = WORKSPACE / "aiPlat-core" / "core" / "management" / "arch_guard_rules.yaml"
BASELINE = WORKSPACE / "scripts" / "baselines" / "arch_guard_messages_baseline.txt"

_MIN_LEN = 40
_GUIDE_RE = re.compile(
    r"(?i)("
    r"应|走|改为|正确路径|粘贴|"
    r"\buse\b|\bvia\b|corefacade|fix\s+root|do\s+not|"
    r"must\s+use|must\s+go|delegate|barrel"
    r")"
)


def _walk_rules(node: Any, acc: List[Dict[str, Any]]) -> None:
    """收集带 id+message 的规则 dict。

    Args:
        node: YAML 节点。
        acc: 输出列表。
    """
    if isinstance(node, list):
        for item in node:
            _walk_rules(item, acc)
    elif isinstance(node, dict):
        rid = node.get("id")
        msg = node.get("message") or node.get("msg")
        if isinstance(rid, str) and isinstance(msg, str):
            acc.append(node)
        for val in node.values():
            _walk_rules(val, acc)


def _load_rules() -> List[Dict[str, Any]]:
    """读取 arch_guard_rules.yaml 全部规则。

    Returns:
        规则 dict 列表。
    """
    if yaml is None:
        raise RuntimeError("PyYAML required for check_arch_guard_messages")
    if not RULES.is_file():
        raise FileNotFoundError(str(RULES))
    data = yaml.safe_load(RULES.read_text(encoding="utf-8"))
    acc: List[Dict[str, Any]] = []
    _walk_rules(data, acc)
    return acc


def _message_is_strong(message: str) -> bool:
    """判断 message 是否含「禁什么 + 走正路」指引。

    Args:
        message: 规则 message 字段。

    Returns:
        True 表示达标。
    """
    text = (message or "").strip()
    if len(text) < _MIN_LEN:
        return False
    return bool(_GUIDE_RE.search(text))


def _weak_fingerprints(rules: List[Dict[str, Any]]) -> Set[str]:
    """弱 message 规则指纹（稳定 id）。

    Args:
        rules: 规则列表。

    Returns:
        指纹集合 ``id\\tmessage_prefix``。
    """
    out: Set[str] = set()
    for rule in rules:
        rid = str(rule.get("id") or "").strip()
        msg = str(rule.get("message") or rule.get("msg") or "").strip()
        if not rid or _message_is_strong(msg):
            continue
        # 去掉截断边界空格，避免写盘 strip 后指纹漂移
        prefix = msg[:80].rstrip()
        out.add(f"{rid}\t{prefix}")
    return out


def _load_baseline() -> Set[str]:
    """读取基线指纹。

    Returns:
        基线集合。
    """
    if not BASELINE.is_file():
        return set()
    fps: Set[str] = set()
    for line in BASELINE.read_text(encoding="utf-8").splitlines():
        s = line.rstrip("\n\r").strip()
        if not s or s.startswith("#"):
            continue
        # 与 _weak_fingerprints 一致：截断边界空格不进指纹
        if "\t" in s:
            rid, prefix = s.split("\t", 1)
            s = f"{rid.strip()}\t{prefix.rstrip()}"
        fps.add(s)
    return fps


def _write_baseline(fps: Set[str]) -> None:
    """写基线文件。

    Args:
        fps: 指纹集合。
    """
    BASELINE.parent.mkdir(parents=True, exist_ok=True)
    lines = sorted(fps)
    body = (
        "# arch_guard_messages_baseline — weak message fingerprint ratchet (Lauren §4)\n"
        "# Rebuild: python3 scripts/check_arch_guard_messages.py --rebuild\n"
        + "\n".join(lines)
        + ("\n" if lines else "")
    )
    BASELINE.write_text(body, encoding="utf-8")


def check_arch_guard_messages() -> int:
    """对比基线：仅新增弱 message 失败（公开入口 / ``--check``）。

    Returns:
        进程退出码；0 通过。
    """
    rules = _load_rules()
    weak = _weak_fingerprints(rules)
    base = _load_baseline()
    if not base and weak:
        print(
            f"WARN: arch_guard message baseline empty (weak={len(weak)}). "
            "Run: python3 scripts/check_arch_guard_messages.py --rebuild"
        )
        print("FAIL: missing baseline — rebuild required before CI can ratchet")
        return 1
    new = sorted(weak - base)
    if new:
        print(f"FAIL: {len(new)} NEW weak arch_guard message(s) beyond baseline (Lauren §4)")
        print("      message must be ≥40 chars and name the correct path (应/走/Use/via/CoreFacade/…).")
        print("      Do NOT raise the baseline to mask new weak messages.")
        for fp in new[:30]:
            print(f"  + {fp}")
        return 1
    if len(weak) < len(base):
        print(
            f"PASS: arch_guard messages {len(weak)} weak < baseline {len(base)} — ratchet down! "
            "Lock: python3 scripts/check_arch_guard_messages.py --rebuild"
        )
    else:
        print(
            f"PASS: arch_guard messages at/under baseline "
            f"(weak={len(weak)} ≤ {len(base) or len(weak)}; rules={len(rules)})"
        )
    return 0


def _cmd_rebuild() -> int:
    """按当前弱 message 重写基线。

    Returns:
        退出码。
    """
    rules = _load_rules()
    weak = _weak_fingerprints(rules)
    _write_baseline(weak)
    print(f"Wrote {BASELINE} ({len(weak)} weak fingerprints; rules={len(rules)})")
    return 0


def _cmd_self_test() -> int:
    """最小自测。

    Returns:
        退出码。
    """
    assert _message_is_strong(
        "platform directly instantiates PipelineEngine (use CoreFacade) — do not bypass"
    )
    assert not _message_is_strong("app imports core")
    assert not _message_is_strong("short")
    print("PASS: check_arch_guard_messages self-test")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """CLI 入口。

    Args:
        argv: 可选参数列表。

    Returns:
        退出码。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--check", action="store_true", help="compare against baseline")
    ap.add_argument("--rebuild", action="store_true", help="rewrite baseline")
    ap.add_argument("--self-test", action="store_true", help="run unit checks")
    args = ap.parse_args(argv)
    if args.self_test:
        return _cmd_self_test()
    if args.rebuild:
        return _cmd_rebuild()
    if args.check:
        return check_arch_guard_messages()
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
