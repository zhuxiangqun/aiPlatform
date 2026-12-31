#!/usr/bin/env python3
"""NORM-CONTENT-003：workflow ``config.prompt`` 多行正文指纹门。

扫描仓内 workflow JSON/YAML 的 ``config.prompt``（含 ``data.config.prompt``）：
- 多行或长度 ≥80 的正文视为 SOP 型 prompt（应迁 ``prompt_extra`` / AGENT / prompt_loader）
- 归一化 hash 与 AGENT.md / SKILL.md 正文指纹撞车 → 重复真相源

默认 WARNING；``--strict`` / ``AIPLAT_WORKFLOW_PROMPT_STRICT=1`` 硬拦。
存量指纹可登记 ``workflow_prompt_fingerprint_baseline.yaml``（grandfather）。
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "scripts" / "baselines" / "workflow_prompt_fingerprint_baseline.yaml"
_SKIP_PARTS = (
    "/tests/",
    "/__pycache__/",
    "/.venv/",
    "/node_modules/",
    "/.git/",
    "/tmp/",
    "/reports/",
)
_MIN_BODY_LEN = 80
_WORKFLOW_NAME_RE = re.compile(r"workflow", re.I)
_CORPUS_GLOBS = (
    "**/AGENT.md",
    "**/SKILL.md",
)


def _rel(p: Path) -> str:
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def normalize_prompt(text: str) -> str:
    """空白归一化，便于跨文件指纹比对。

    Args:
        text: 原始 prompt。
    """
    return re.sub(r"\s+", " ", (text or "").strip()).lower()


def fingerprint(text: str) -> str:
    """SHA256 前 16 hex。

    Args:
        text: 原始或已归一化文本。
    """
    norm = normalize_prompt(text)
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:16]


def is_body_prompt(text: str) -> bool:
    """多行或够长 → SOP 型正文。

    Args:
        text: prompt 字符串。
    """
    if not isinstance(text, str):
        return False
    s = text.strip()
    if not s:
        return False
    if "\n" in text and len(s) >= 20:
        return True
    return len(s) >= _MIN_BODY_LEN


def _walk_config_prompts(obj: Any, path_hint: str = "") -> List[Tuple[str, str]]:
    """递归收集 config.prompt 字符串。

    Args:
        obj: JSON/YAML 树。
        path_hint: 点路径提示。
    """
    hits: List[Tuple[str, str]] = []
    if isinstance(obj, dict):
        cfg = obj.get("config")
        if isinstance(cfg, dict) and isinstance(cfg.get("prompt"), str):
            hits.append((f"{path_hint}.config.prompt".lstrip("."), cfg["prompt"]))
        for k, v in obj.items():
            child = f"{path_hint}.{k}" if path_hint else str(k)
            hits.extend(_walk_config_prompts(v, child))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            hits.extend(_walk_config_prompts(item, f"{path_hint}[{i}]"))
    return hits


def _load_structured(path: Path) -> Optional[Any]:
    """读 JSON 或 YAML。

    Args:
        path: 文件。
    """
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return None
    if path.suffix.lower() == ".json":
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # 部分「.yaml」实为 JSON；.json 失败则试 YAML
            try:
                return yaml.safe_load(text)
            except Exception:
                return None
    try:
        return yaml.safe_load(text)
    except Exception:
        try:
            return json.loads(text)
        except Exception:
            return None


def _is_workflow_path(rel: str) -> bool:
    """是否 workflow 相关路径。

    Args:
        rel: 相对路径。
    """
    low = rel.lower()
    if any(s in f"/{rel}" or s in rel for s in _SKIP_PARTS):
        return False
    if "/workflow_templates/" in low or "/workflows/" in low:
        return True
    name = Path(rel).name.lower()
    if _WORKFLOW_NAME_RE.search(name) and name.endswith((".json", ".yaml", ".yml")):
        return True
    return False


def collect_workflow_prompts() -> List[Dict[str, str]]:
    """返回 workflow config.prompt 正文命中。

    Returns:
        每项含 path/locator/fp/preview。
    """
    out: List[Dict[str, str]] = []
    for root_name in ("aiPlat-core", "aiPlat-platform", "aiPlat-management"):
        root = ROOT / root_name
        if not root.is_dir():
            continue
        for p in root.rglob("*"):
            if not p.is_file() or p.suffix.lower() not in {".json", ".yaml", ".yml"}:
                continue
            rel = _rel(p)
            if not _is_workflow_path(rel):
                continue
            data = _load_structured(p)
            if data is None:
                continue
            for locator, prompt in _walk_config_prompts(data):
                if not is_body_prompt(prompt):
                    continue
                out.append(
                    {
                        "path": rel,
                        "locator": locator,
                        "fp": fingerprint(prompt),
                        "preview": normalize_prompt(prompt)[:80],
                    }
                )
    return out


def collect_corpus_fingerprints() -> Dict[str, str]:
    """AGENT.md / SKILL.md 正文指纹 → 路径。

    Returns:
        fp → 相对路径。
    """
    fps: Dict[str, str] = {}
    for root_name in ("aiPlat-core", "aiPlat-platform"):
        root = ROOT / root_name
        if not root.is_dir():
            continue
        for pattern in _CORPUS_GLOBS:
            for p in root.glob(pattern):
                if not p.is_file():
                    continue
                rel = _rel(p)
                if any(s in f"/{rel}" or s in rel for s in _SKIP_PARTS):
                    continue
                try:
                    text = p.read_text(encoding="utf-8")
                except (OSError, UnicodeDecodeError):
                    continue
                # 去掉 YAML frontmatter
                if text.startswith("---"):
                    parts = text.split("---", 2)
                    if len(parts) >= 3:
                        text = parts[2]
                if len(normalize_prompt(text)) < _MIN_BODY_LEN:
                    continue
                fps[fingerprint(text)] = rel
    return fps


def load_baseline() -> Dict[str, Any]:
    """加载 grandfather 指纹基线。"""
    if not BASELINE.is_file():
        return {"version": 1, "fingerprints": []}
    data = yaml.safe_load(BASELINE.read_text(encoding="utf-8")) or {}
    return data if isinstance(data, dict) else {"version": 1, "fingerprints": []}


def allowed_fps(data: Dict[str, Any]) -> Set[str]:
    """基线指纹集合。

    Args:
        data: baseline 根。
    """
    out: Set[str] = set()
    for item in data.get("fingerprints") or []:
        if isinstance(item, str):
            out.add(item)
        elif isinstance(item, dict) and item.get("fp"):
            out.add(str(item["fp"]))
    return out


def rebuild_baseline(
    prompts: List[Dict[str, str]], prev: Dict[str, Any]
) -> str:
    """重建 baseline YAML。

    Args:
        prompts: 当前命中。
        prev: 旧 baseline。
    """
    old_reason: Dict[str, str] = {}
    for item in prev.get("fingerprints") or []:
        if isinstance(item, dict) and item.get("fp"):
            old_reason[str(item["fp"])] = str(item.get("reason") or "grandfather")
    header = [
        "# NORM-CONTENT-003：workflow config.prompt 正文指纹 grandfather",
        "# 新增多行 config.prompt 应迁 prompt_extra / AGENT.md / prompt_loader；",
        "# 与 AGENT/SKILL 撞指纹禁止。",
        "version: 1",
        "updated: '2026-12-30'",
    ]
    seen: Set[str] = set()
    body: List[str] = []
    for hit in sorted(prompts, key=lambda h: (h["path"], h["locator"])):
        fp = hit["fp"]
        if fp in seen:
            continue
        seen.add(fp)
        reason = old_reason.get(fp) or "grandfather"
        body.append(f"  - fp: {fp}")
        body.append(f"    reason: {reason}")
        body.append(f"    path: {hit['path']}")
        body.append(f"    locator: {hit['locator']}")
    if not body:
        header.append("fingerprints: []")
        return "\n".join(header) + "\n"
    header.append("fingerprints:")
    return "\n".join(header + body) + "\n"


def check(*, strict: bool = False, warn_only: bool = False) -> int:
    """对照基线 + AGENT/SKILL 撞指纹。

    Args:
        strict: 未登记 / 撞指纹 → ERROR。
        warn_only: 永不 exit 1。
    """
    prompts = collect_workflow_prompts()
    corpus = collect_corpus_fingerprints()
    allow = allowed_fps(load_baseline())

    duplicates: List[Tuple[str, str, str]] = []
    extras: List[Dict[str, str]] = []

    for hit in prompts:
        fp = hit["fp"]
        corp = corpus.get(fp)
        tag = "OK"
        if corp:
            tag = "DUP"
            duplicates.append((hit["path"], corp, fp))
        elif fp not in allow:
            tag = "EXTRA"
            extras.append(hit)
        print(
            f"{tag} {hit['path']} @{hit['locator']} fp={fp} "
            f"preview={hit['preview']!r}"
            + (f" corpus={corp}" if corp else "")
        )

    if not prompts:
        print("OK workflow prompt fingerprint (bodies=0)")
        return 0

    problems = len(duplicates) + len(extras)
    if problems == 0:
        print(
            f"OK workflow prompt fingerprint "
            f"(bodies={len(prompts)} dups=0 extras=0)"
        )
        return 0

    msg = (
        f"workflow config.prompt bodies: dups={len(duplicates)} "
        f"extras={len(extras)} (move to prompt_extra/AGENT/prompt_loader)"
    )
    if warn_only:
        print(f"WARNING: {msg}")
        return 0
    if strict:
        print(f"ERROR: {msg}")
        print(
            "ERROR: remove duplicate SOP from workflow JSON, or register "
            "scripts/baselines/workflow_prompt_fingerprint_baseline.yaml"
        )
        return 1
    print(f"WARNING: {msg} (set --strict / AIPLAT_WORKFLOW_PROMPT_STRICT=1 to hard-fail)")
    return 0


def main(argv: List[str] | None = None) -> int:
    """CLI。

    Args:
        argv: 可选参数。
    """
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--warn-only", action="store_true")
    ap.add_argument("--rebuild", action="store_true")
    args = ap.parse_args(argv)
    if args.rebuild:
        prompts = collect_workflow_prompts()
        BASELINE.parent.mkdir(parents=True, exist_ok=True)
        BASELINE.write_text(
            rebuild_baseline(prompts, load_baseline()), encoding="utf-8"
        )
        print(f"rebuilt {BASELINE} bodies={len(prompts)}")
        return 0
    return check(strict=bool(args.strict), warn_only=bool(args.warn_only))


if __name__ == "__main__":
    sys.exit(main())
