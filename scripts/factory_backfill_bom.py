#!/usr/bin/env python3
"""旧工厂项目：一键把「仅落盘」资产补进 architecture.capability_bom（§C.3）。

用法：
  python3 scripts/factory_backfill_bom.py --project prj_xxx
  python3 scripts/factory_backfill_bom.py --app videosense --arch ~/.aiplat/output/prj_xxx/architecture.json
  python3 scripts/factory_backfill_bom.py --project prj_xxx --dry-run

非目标：不改 Skill 正文；不自动部署。
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def _workspace_root() -> Path:
    return Path(__file__).resolve().parents[1]


def _ensure_path() -> None:
    root = _workspace_root()
    for p in (root / "aiPlat-core", root / "aiPlat-platform", root / "aiPlat-infra"):
        s = str(p)
        if s not in sys.path:
            sys.path.insert(0, s)


def _load_arch(path: Path) -> dict | None:
    if not path.is_file():
        return None
    raw = path.read_text(encoding="utf-8")
    if raw.lstrip().startswith("{"):
        obj = json.loads(raw)
        return obj if isinstance(obj, dict) else None
    return {"raw_output": raw}


def main(argv: list[str] | None = None) -> int:
    """CLI 入口。

    Args:
        argv: 可选参数列表。

    Returns:
        进程退出码。
    """
    parser = argparse.ArgumentParser(
        description="Backfill capability_bom for disk-only factory assets"
    )
    parser.add_argument("--project", default="", help="工厂 project_id（读 ~/.aiplat/output/{id}/architecture.json）")
    parser.add_argument("--app", default="", help="工厂 app 名（默认=project）")
    parser.add_argument("--arch", default="", help="architecture.json 路径覆盖")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="只打印将补开项，不写盘",
    )
    args = parser.parse_args(argv)

    _ensure_path()
    from core.harness.maintenance.asset_admit import (
        backfill_capability_bom,
        list_factory_app_asset_inventory,
    )
    from core.utils.paths import get_aiplat_home

    project = str(args.project or "").strip()
    app = str(args.app or project).strip()
    if not app:
        print("error: need --project or --app", file=sys.stderr)
        return 2

    if args.arch:
        arch_path = Path(args.arch).expanduser()
    elif project:
        arch_path = Path(get_aiplat_home()) / "output" / project / "architecture.json"
    else:
        print("error: need --arch when --project omitted", file=sys.stderr)
        return 2

    architecture = _load_arch(arch_path)
    if architecture is None:
        print(f"error: architecture missing: {arch_path}", file=sys.stderr)
        return 1

    inv = list_factory_app_asset_inventory(app, architecture=architecture)
    disk_only = list(inv.get("disk_only") or [])
    if not disk_only:
        print(json.dumps({"ok": True, "added": [], "message": "no_disk_only", "app": app}, ensure_ascii=False, indent=2))
        return 0

    if args.dry_run:
        print(
            json.dumps(
                {
                    "ok": True,
                    "dry_run": True,
                    "app": app,
                    "arch": str(arch_path),
                    "would_add": disk_only,
                    "deploy_blocked": inv.get("deploy_blocked"),
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return 0

    result = backfill_capability_bom(architecture, disk_only)
    if not result.get("ok"):
        print(json.dumps(result, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1
    new_arch = result.get("architecture")
    arch_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(new_arch, ensure_ascii=False, indent=2)
    arch_path.write_text(text if text.endswith("\n") else text + "\n", encoding="utf-8")
    inv2 = list_factory_app_asset_inventory(app, architecture=new_arch)
    print(
        json.dumps(
            {
                "ok": True,
                "app": app,
                "wrote": str(arch_path),
                "added": result.get("added") or [],
                "skipped": result.get("skipped") or [],
                "disk_only_count": inv2.get("disk_only_count"),
                "deploy_blocked": inv2.get("deploy_blocked"),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
