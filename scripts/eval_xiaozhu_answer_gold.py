#!/usr/bin/env python3
"""小朱答法金标 CLI — 问句+pageData 确定性回归（无 LLM）。

Usage:
  python3 scripts/eval_xiaozhu_answer_gold.py \\
    --gold-dir aiPlat-core/workspace_seeds/eval/xiaozhu_answer_gold

  python3 scripts/eval_xiaozhu_answer_gold.py --install-seeds --tenant-id eval-v1
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "aiPlat-core"))


def main(argv: list | None = None) -> int:
    """跑小朱答法金标或安装种子。

    Args:
        argv: 命令行参数；None 用 sys.argv。
    """
    parser = argparse.ArgumentParser(description="xiaozhu answer gold (guides/verify_gate)")
    parser.add_argument("--gold-dir", default="", help="default: ~/.aiplat/eval/xiaozhu_answer_gold")
    parser.add_argument("--case-id", action="append", default=[], help="filter case id (repeatable)")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--tenant-id", default="", help="tenant-scoped gold/report dirs")
    parser.add_argument("--no-persist", action="store_true", help="do not append JSONL report")
    parser.add_argument(
        "--install-seeds",
        action="store_true",
        help="copy workspace_seeds → tenant gold dir",
    )
    parser.add_argument("--json", action="store_true", help="print full JSON")
    args = parser.parse_args(argv)

    from core.apps.evaluation.xiaozhu_answer_gold import (
        default_gold_dir,
        run_xiaozhu_answer_gold_eval,
    )

    if args.install_seeds:
        import shutil

        src = _ROOT / "aiPlat-core" / "workspace_seeds" / "eval" / "xiaozhu_answer_gold"
        dests: list[Path] = []
        tid = (args.tenant_id or "").strip()
        if tid:
            dests.append(default_gold_dir(tid))
        else:
            dests.append(default_gold_dir(""))
            dests.append(default_gold_dir("eval-v1"))
        n_files = 0
        for dest in dests:
            dest.mkdir(parents=True, exist_ok=True)
            for f in sorted(src.glob("*.yaml")):
                shutil.copy2(f, dest / f.name)
                n_files += 1
            print(f"installed {len(list(src.glob('*.yaml')))} seed files → {dest}")
        return 0 if n_files else 1

    out = run_xiaozhu_answer_gold_eval(
        gold_dir=args.gold_dir or None,
        case_ids=args.case_id or None,
        limit=args.limit,
        tenant_id=args.tenant_id,
        persist=not args.no_persist,
    )

    if args.json:
        print(json.dumps(out, indent=2, ensure_ascii=False))
    else:
        print(
            f"ok={out.get('ok')} scored={out.get('scored_count')}/{out.get('case_count')} "
            f"pass={out.get('pass_count')} fail={out.get('fail_count')} "
            f"rate={out.get('pass_rate')} elapsed={out.get('elapsed_sec')}s"
        )
        for c in out.get("cases") or []:
            status = "ok" if c.get("ok") else c.get("reason") or "fail"
            print(f"  - {c.get('id')}: {status}")

    return 0 if out.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
