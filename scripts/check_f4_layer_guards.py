#!/usr/bin/env python3
"""F4-min：层边界 ratchet（infra↛harness；core 生产禁止直载模型库）。

非目标：不宣称「全绿」；存量走 baseline；新增违规才失败。
退出码：新增违规 → 1；干净/仅基线内 → 0。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "scripts" / "baselines" / "f4_layer_guards_baseline.txt"
# Permanent path prefixes (same as baseline intent; keep for clarity in output)
_PERMANENT_PREFIXES = (
    "aiPlat-core/core/apps/finetune/",
    "aiPlat-core/core/harness/infrastructure/infra_embedding_adapter.py",
    "aiPlat-core/core/harness/infrastructure/infra_reranker_adapter.py",
    "aiPlat-core/core/harness/infrastructure/infra_audio_adapter.py",
)

_INFRA_FORBIDDEN = re.compile(
    r"^\s*(from|import)\s+(core\.harness|aiPlat-core\.core\.harness)\b"
)
_CORE_MODEL_LIBS = re.compile(
    r"^\s*(from|import)\s+(sentence_transformers|faster_whisper|PaddleOCR)\b"
    r"|^\s*from\s+transformers\s+import\b"
)

_SKIP_DIR_PARTS = {
    ".venv",
    "node_modules",
    "__pycache__",
    "/tests/",
    "/scripts/",
}


def _skip(path: Path) -> bool:
    s = str(path).replace("\\", "/")
    if any(p in s for p in _SKIP_DIR_PARTS):
        return True
    name = path.name
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    return False


def _scan(root: Path, pattern: re.Pattern[str]) -> list[str]:
    hits: list[str] = []
    if not root.is_dir():
        return hits
    for p in root.rglob("*.py"):
        if _skip(p):
            continue
        try:
            text = p.read_text(encoding="utf-8")
        except OSError:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if pattern.search(line):
                rel = p.relative_to(ROOT).as_posix()
                hits.append(f"{rel}:{i}:{line.strip()}")
    return hits


def _load_baseline() -> set[str]:
    if not BASELINE.is_file():
        return set()
    out: set[str] = set()
    for line in BASELINE.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        out.add(s)
    return out


def _path_of(hit: str) -> str:
    return hit.split(":", 1)[0]


def main() -> int:
    """跑 F4 ratchet。

    Returns:
        0 若无新增违规；1 若有。
    """
    baseline = _load_baseline()
    infra_hits = _scan(ROOT / "aiPlat-infra", _INFRA_FORBIDDEN)
    core_hits: list[str] = []
    for sub in (
        "aiPlat-core/core/apps",
        "aiPlat-core/core/harness",
        "aiPlat-core/core/api",
    ):
        core_hits.extend(_scan(ROOT / sub, _CORE_MODEL_LIBS))

    ok = True
    if infra_hits:
        ok = False
        print(f"F4 FAIL: infra→harness imports ({len(infra_hits)})")
        for h in infra_hits[:20]:
            print(f"  {h}")
    else:
        print("F4 PASS: infra↛harness")

    def _allowed(path: str) -> bool:
        if path in baseline:
            return True
        return any(path.startswith(p) or path == p for p in _PERMANENT_PREFIXES)

    new_core = [h for h in core_hits if not _allowed(_path_of(h))]
    known = [h for h in core_hits if _allowed(_path_of(h))]
    print(
        f"F4 model-lib hits: total={len(core_hits)} allowed={len(known)} new={len(new_core)}"
    )
    if new_core:
        ok = False
        print("F4 FAIL: new core direct model-lib imports (not in baseline)")
        for h in new_core[:20]:
            print(f"  {h}")
    else:
        print("F4 PASS: no new core model-lib imports beyond baseline")

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
