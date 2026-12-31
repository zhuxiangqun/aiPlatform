#!/usr/bin/env python3
"""Validate `.aiplat/defect_gate/receipt.json` for local push / PR unlock.

Local only: Cursor hook + agents. CI「Zero-findings」默认不强制非作者 Approve
（见 scripts/defect_gate_independence.py）；作者回执仍只锁本地 push/PR。

Exit 0 only when status=pass, findings_count=0, all five checks pass,
diff_sha256 matches `git diff <merge-base> HEAD` with the receipt excluded,
and the worktree is clean outside the receipt (unless --allow-dirty).

规范清单回执字段（默认必填；``AIPLAT_NORM_CHECKLIST_STRICT=0`` 时缺省仅 WARNING）::

    norm_checklist_pass: true | false | not_applicable
    arch_guard_pass: true | false
    norm_ids_checked: [NORM-…]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SCHEMA = "aiplat.defect_gate.v1"
REQUIRED_CHECKS = (
    "old_fallback",
    "call_signatures",
    "failure_as_success",
    "second_implementation",
    "self_certifying_health",
)
NORM_CHECKLIST_VALUES = ("true", "false", "not_applicable")
SCOPE_VALUES = ("docs-only", "non-sensitive", "sensitive-full")
DEFAULT_RECEIPT = Path(".aiplat/defect_gate/receipt.json")
RECEIPT_REL = ".aiplat/defect_gate/receipt.json"
# 修正 #4：敏感路径须全覆盖或显式 scope + 理由（禁止 30% 凑数）
_SENSITIVE_PATH_RES = (
    re.compile(r"(^|/|\\)harness(/|\\)"),
    re.compile(r"policy_gate", re.I),
    re.compile(r"(^|/|\\)model_injection\.py$"),
    re.compile(r"(^|/|\\)api(/|\\)routers(/|\\)"),
)
_SCRIPTS = Path(__file__).resolve().parent
if str(_SCRIPTS) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS))


def _repo_root() -> Path:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--show-toplevel"],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return Path(out)
    except (subprocess.CalledProcessError, FileNotFoundError):
        return Path.cwd()


def _git_sha(ref: str = "HEAD") -> str:
    return subprocess.check_output(
        ["git", "rev-parse", ref],
        stderr=subprocess.DEVNULL,
        text=True,
    ).strip()


def merge_base_with(base_ref: str) -> str:
    """merge_base_with。

    Args:
        base_ref: base_ref 参数。
    """
    return subprocess.check_output(
        ["git", "merge-base", "HEAD", base_ref],
        stderr=subprocess.DEVNULL,
        text=True,
    ).strip()


def reviewed_diff_sha(merge_base: str, rev: str = "HEAD") -> str:
    """SHA-256 of the merge diff, excluding the receipt file itself.

    Args:
        merge_base: merge_base 参数。
        rev: rev 参数。
    """
    blob = subprocess.check_output(
        [
            "git",
            "-c",
            "core.quotepath=false",
            "diff",
            "--binary",
            "--full-index",
            "--no-color",
            "--no-ext-diff",
            merge_base,
            rev,
            "--",
            ".",
            f":(exclude){RECEIPT_REL}",
        ],
        stderr=subprocess.DEVNULL,
    )
    return hashlib.sha256(blob).hexdigest()


def command_needs_gate(command: str) -> bool:
    """True when the shell command itself pushes or opens a PR.

    Args:
        command: command 参数。
    """
    visible = _unquoted_shell(command or "")
    if re.search(r"(?:^|[;&|\n])\s*gh\s+pr\s+create(?:\s|$)", visible):
        return True
    if re.search(r"(?:^|[;&|\n])\s*git\s+push(?:\s|$)", visible):
        return True
    return False


def _unquoted_shell(command: str) -> str:
    """Drop quoted regions and heredoc bodies so message text is not a command."""
    text = command.replace("\r\n", "\n")
    text = re.sub(
        r"<<-?\s*'?\\?EOF'?\n.*?\nEOF\b",
        " ",
        text,
        flags=re.S,
    )
    out: List[str] = []
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in ("'", '"'):
            quote = ch
            i += 1
            while i < n and text[i] != quote:
                if quote == '"' and text[i] == "\\" and i + 1 < n:
                    i += 2
                    continue
                i += 1
            i += 1
            out.append(" ")
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def dirty_paths_outside_receipt() -> List[str]:
    """Uncommitted paths other than the receipt. Those are not in HEAD's diff."""
    out = subprocess.check_output(
        ["git", "status", "--porcelain", "-uall"],
        stderr=subprocess.DEVNULL,
        text=True,
    )
    dirty: List[str] = []
    for line in out.splitlines():
        if len(line) < 4:
            continue
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1].strip()
        if path == RECEIPT_REL:
            continue
        # Local scratch / clones — not merge-bound product diffs.
        if path == "tmp" or path.startswith("tmp/"):
            continue
        dirty.append(path)
    return dirty


def _load(path: Path) -> Dict[str, Any]:
    with path.open(encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("receipt must be a JSON object")
    return data


def _norm_fields_present(data: Dict[str, Any]) -> bool:
    return all(
        k in data
        for k in ("norm_checklist_pass", "arch_guard_pass", "norm_ids_checked")
    )


def is_sensitive_path(path: str) -> bool:
    """是否敏感合入面（harness / policy_gate / model_injection / api/routers）。

    Args:
        path: 相对仓库路径。
    """
    p = (path or "").replace("\\", "/")
    return any(rx.search(p) for rx in _SENSITIVE_PATH_RES)


def resolve_receipt_scope(data: Dict[str, Any]) -> Tuple[str, str]:
    """解析 scope 与理由（专用字段优先，其次 note 内 ``scope:``）。

    Args:
        data: receipt 对象。

    Returns:
        (scope|'', reason)
    """
    scope = str(data.get("scope") or "").strip().lower()
    reason = str(data.get("scope_reason") or "").strip()
    note = str(data.get("note") or "")
    if not scope:
        m = re.search(
            r"\bscope:\s*(docs-only|non-sensitive|sensitive-full)\b",
            note,
            re.I,
        )
        if m:
            scope = m.group(1).lower()
    if not reason and note:
        # 取 scope 后括号/短句作理由；否则整段 note（≥8）
        m2 = re.search(
            r"\bscope:\s*(?:docs-only|non-sensitive|sensitive-full)\s*"
            r"[\(\[]?([^\]\);]+)",
            note,
            re.I,
        )
        if m2 and len(m2.group(1).strip()) >= 8:
            reason = m2.group(1).strip()[:200]
        elif len(note.strip()) >= 8:
            reason = note.strip()[:200]
    return scope, reason


def validate_sensitive_scope(
    data: Dict[str, Any],
    changed: Optional[List[str]],
    *,
    strict: bool = True,
) -> Tuple[List[str], List[str]]:
    """敏感路径全覆盖 / 显式 scope（修正 #4）。

    Args:
        data: receipt。
        changed: merge diff 路径；None 跳过。
        strict: True 时违规硬拦。

    Returns:
        (errors, warnings)
    """
    errors: List[str] = []
    warnings: List[str] = []
    if changed is None:
        return errors, warnings
    sensitive = sorted({p for p in changed if is_sensitive_path(p)})
    scope, reason = resolve_receipt_scope(data)
    if not sensitive:
        if scope in ("docs-only", "non-sensitive") and len(reason) < 8:
            msg = (
                "scope=docs-only|non-sensitive requires scope_reason or "
                "note reason (≥8 chars)"
            )
            (errors if strict else warnings).append(msg)
        return errors, warnings

    # 有敏感路径：禁止用 docs-only/non-sensitive 开脱
    if scope in ("docs-only", "non-sensitive"):
        msg = (
            f"sensitive paths in diff ({len(sensitive)}) cannot use "
            f"scope={scope}; use sensitive-full or shrink the change"
        )
        (errors if strict else warnings).append(msg)
        return errors, warnings

    if scope != "sensitive-full":
        msg = (
            f"sensitive paths in diff ({len(sensitive)}): set "
            "scope=sensitive-full (full review of those files) or "
            "narrow the PR; forbid 30%-file sampling"
        )
        (errors if strict else warnings).append(msg)
        return errors, warnings

    if len(reason) < 8:
        msg = "scope=sensitive-full requires scope_reason or note (≥8 chars)"
        (errors if strict else warnings).append(msg)

    reviewed = data.get("sensitive_paths_reviewed")
    if isinstance(reviewed, list) and reviewed:
        missing = [p for p in sensitive if p not in {str(x) for x in reviewed}]
        if missing:
            msg = (
                f"sensitive_paths_reviewed missing {len(missing)} path(s): "
                f"{missing[:5]}"
            )
            (errors if strict else warnings).append(msg)
    return errors, warnings


def validate_norm_receipt_fields(
    data: Dict[str, Any],
    *,
    strict: bool = False,
) -> Tuple[List[str], List[str]]:
    """校验规范门回执三字段。

    Args:
        data: receipt JSON。
        strict: True 时缺字段进 errors；False 时仅 warnings。

    Returns:
        (errors, warnings)
    """
    errors: List[str] = []
    warnings: List[str] = []
    present = _norm_fields_present(data)
    if not present:
        msg = (
            "norm fields missing "
            "(norm_checklist_pass / arch_guard_pass / norm_ids_checked); "
            "run: python3 scripts/norm_checklist_for_diff.py"
        )
        if strict:
            errors.append(msg)
        else:
            warnings.append(msg)
        return errors, warnings

    ncp = str(data.get("norm_checklist_pass") or "").strip().lower()
    # 允许 JSON bool
    if isinstance(data.get("norm_checklist_pass"), bool):
        ncp = "true" if data["norm_checklist_pass"] else "false"
    if ncp not in NORM_CHECKLIST_VALUES:
        errors.append(
            "norm_checklist_pass must be true|false|not_applicable "
            f"(got {data.get('norm_checklist_pass')!r})"
        )

    agp = data.get("arch_guard_pass")
    if isinstance(agp, bool):
        pass
    elif str(agp).strip().lower() in ("true", "false"):
        pass
    else:
        errors.append("arch_guard_pass must be true or false")

    ids = data.get("norm_ids_checked")
    if not isinstance(ids, list):
        errors.append("norm_ids_checked must be a list")
    else:
        for i, nid in enumerate(ids):
            if not str(nid).startswith("NORM-"):
                errors.append(f"norm_ids_checked[{i}] must look like NORM-*")

    # 可审计区分：守卫绿 ≠ 规范门
    if (
        ncp == "true"
        and isinstance(agp, bool)
        and agp
        and isinstance(ids, list)
        and not ids
    ):
        warnings.append(
            "norm_checklist_pass=true but norm_ids_checked empty — "
            "prefer not_applicable when no touch_globs hit"
        )
    return errors, warnings


def validate_receipt(
    data: Dict[str, Any],
    *,
    expect_diff: str,
    expect_merge_base: str,
    allow_fail: bool = False,
    norm_strict: bool = False,
    changed_paths: Optional[List[str]] = None,
    sensitive_strict: bool = True,
) -> Tuple[bool, List[str], List[str]]:
    """校验 defect-gate 回执。

    Args:
        data: receipt 对象。
        expect_diff: 期望的 diff_sha256。
        expect_merge_base: 期望的 merge_base。
        allow_fail: 允许 status=fail 的格式校验。
        norm_strict: 规范三字段是否硬拦。
        changed_paths: merge diff 路径（敏感面校验）。
        sensitive_strict: 敏感 scope 是否硬拦。

    Returns:
        (ok, errors, warnings)
    """
    errors: List[str] = []
    warnings: List[str] = []
    if data.get("schema") != SCHEMA:
        errors.append(f"schema must be {SCHEMA!r}, got {data.get('schema')!r}")

    status = str(data.get("status") or "").strip().lower()
    if status not in ("pass", "fail"):
        errors.append("status must be 'pass' or 'fail'")

    try:
        count = int(data.get("findings_count"))
    except (TypeError, ValueError):
        count = -1
        errors.append("findings_count must be an integer")

    findings = data.get("findings")
    if not isinstance(findings, list):
        errors.append("findings must be a list")
        findings = []
    elif count >= 0 and count != len(findings):
        errors.append(
            f"findings_count={count} does not match len(findings)={len(findings)}"
        )

    checks = data.get("checks")
    if not isinstance(checks, dict):
        errors.append("checks must be an object")
        checks = {}
    for key in REQUIRED_CHECKS:
        if key not in checks:
            errors.append(f"checks.{key} missing")
        elif str(checks.get(key) or "").strip().lower() not in ("pass", "fail"):
            errors.append(f"checks.{key} must be 'pass' or 'fail'")

    got_diff = str(data.get("diff_sha256") or "").strip()
    if not got_diff:
        errors.append("diff_sha256 missing")
    elif expect_diff and got_diff != expect_diff:
        errors.append(
            "diff_sha256 does not match the merge diff "
            "(receipt excluded; re-run review after the diff changes)"
        )

    got_base = str(data.get("merge_base") or "").strip()
    if not got_base:
        errors.append("merge_base missing")
    elif expect_merge_base and got_base != expect_merge_base:
        errors.append(
            f"merge_base {got_base[:12]}… != {expect_merge_base[:12]}…"
        )

    for key in ("reviewed_at", "base_ref", "reviewer"):
        if not str(data.get(key) or "").strip():
            errors.append(f"{key} missing")

    if status == "pass":
        if count != 0:
            errors.append("status=pass requires findings_count=0")
        if findings:
            errors.append("status=pass requires empty findings")
        for key in REQUIRED_CHECKS:
            if str(checks.get(key) or "").strip().lower() != "pass":
                errors.append(f"status=pass requires checks.{key}=pass")
    elif status == "fail" and not allow_fail:
        errors.append("receipt status=fail — fix findings before PR/push")

    n_err, n_warn = validate_norm_receipt_fields(data, strict=norm_strict)
    errors.extend(n_err)
    warnings.extend(n_warn)

    s_err, s_warn = validate_sensitive_scope(
        data, changed_paths, strict=sensitive_strict
    )
    errors.extend(s_err)
    warnings.extend(s_warn)

    return (len(errors) == 0), errors, warnings


def main(argv: Optional[List[str]] = None) -> int:
    """main。

    Args:
        argv: argv 参数。
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--receipt",
        type=Path,
        default=None,
        help=f"path to receipt (default: {DEFAULT_RECEIPT})",
    )
    parser.add_argument(
        "--base",
        default="origin/main",
        help="base ref used to compute merge-base (default: origin/main)",
    )
    parser.add_argument(
        "--allow-fail",
        action="store_true",
        help="accept a well-formed fail receipt (report only; still exit 1)",
    )
    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="do not fail when uncommitted files exist outside the receipt",
    )
    parser.add_argument(
        "--print-template",
        action="store_true",
        help="print a pass template for current HEAD and exit 0",
    )
    args = parser.parse_args(argv)

    root = _repo_root()
    os.chdir(root)

    # 默认 STRICT；显式 =0 才降级为缺字段 WARNING
    _ncs = os.environ.get("AIPLAT_NORM_CHECKLIST_STRICT", "1").strip().lower()
    norm_strict = _ncs not in ("0", "false", "no", "off")
    _scs = os.environ.get("AIPLAT_SENSITIVE_SCOPE_STRICT", "1").strip().lower()
    sensitive_strict = _scs not in ("0", "false", "no", "off")

    # Template before bypass so AIPLAT_DEFECT_GATE=0 cannot swallow --print-template.
    if args.print_template:
        try:
            merge_base = merge_base_with(args.base)
            expect_diff = reviewed_diff_sha(merge_base, "HEAD")
            head_sha = _git_sha("HEAD")
        except subprocess.CalledProcessError:
            print(
                f"defect_gate: cannot diff HEAD against {args.base}",
                file=sys.stderr,
            )
            return 2
        # P2：按 touch_globs 预填规范门字段（默认 not_applicable / arch_guard_pass=false）
        norm_fields: Dict[str, Any] = {
            "norm_checklist_pass": "not_applicable",
            "arch_guard_pass": False,
            "norm_ids_checked": [],
        }
        try:
            from norm_checklist_for_diff import (  # type: ignore
                changed_paths,
                match_norms,
                receipt_fields,
            )

            paths = changed_paths(base=args.base)
            hits = match_norms(paths)
            norm_fields = receipt_fields(
                hits,
                checklist_pass="not_applicable",
                arch_guard_pass=False,
            )
            # 去掉仅提示用 note，回执保持三字段干净
            norm_fields.pop("arch_guard_pass_note", None)
        except Exception as e:  # noqa: BLE001 — 模板仍可生成
            print(
                f"defect_gate: norm checklist tip skipped: {e}",
                file=sys.stderr,
            )
        template = {
            "schema": SCHEMA,
            "status": "pass",
            "findings_count": 0,
            "reviewed_at": "",
            "base_ref": args.base,
            "merge_base": merge_base,
            "diff_sha256": expect_diff,
            "head_sha": head_sha,
            "checks": {k: "pass" for k in REQUIRED_CHECKS},
            "findings": [],
            "reviewer": "agent",
            "note": (
                "Local lock only. CI Zero-findings: second write collaborator "
                "auto-hard; solo soft; unknown list can set "
                "AIPLAT_DEFECT_GATE_REQUIRE_NON_AUTHOR_APPROVE=1. "
                "head_sha informational; diff_sha256 is the lock. "
                "架构守卫绿 ≠ 规范门：对照 norm_checklist_for_diff.py 后填写 "
                "norm_checklist_pass / arch_guard_pass / norm_ids_checked。"
                " Sensitive diffs: set scope=sensitive-full + scope_reason; "
                "else scope=docs-only|non-sensitive + reason."
            ),
            "scope": "",
            "scope_reason": "",
            **norm_fields,
        }
        # 预填敏感面提示
        try:
            from norm_checklist_for_diff import changed_paths as _cp  # type: ignore

            _paths = _cp(base=args.base)
            _sens = [p for p in _paths if is_sensitive_path(p)]
            if _sens:
                template["scope"] = "sensitive-full"
                template["scope_reason"] = (
                    f"review all {len(_sens)} sensitive path(s) in merge diff"
                )
                template["sensitive_paths_reviewed"] = _sens
            else:
                template["scope"] = "non-sensitive"
                template["scope_reason"] = "no harness/policy_gate/routers in diff"
        except Exception:  # noqa: BLE001
            pass
        print(json.dumps(template, ensure_ascii=False, indent=2))
        return 0

    if os.environ.get("AIPLAT_DEFECT_GATE", "1").strip().lower() in (
        "0",
        "false",
        "no",
        "off",
    ):
        print("defect_gate: bypassed via AIPLAT_DEFECT_GATE=0", file=sys.stderr)
        return 0

    try:
        merge_base = merge_base_with(args.base)
        expect_diff = reviewed_diff_sha(merge_base, "HEAD")
    except subprocess.CalledProcessError:
        print(
            f"defect_gate: cannot diff HEAD against {args.base}",
            file=sys.stderr,
        )
        return 2

    dirty = dirty_paths_outside_receipt()
    if dirty and not args.allow_dirty:
        print(
            "defect_gate: uncommitted paths outside receipt (use --allow-dirty to warn only):",
            file=sys.stderr,
        )
        for path in dirty[:8]:
            print(f"  - {path}", file=sys.stderr)
        if len(dirty) > 8:
            print(f"  - … {len(dirty) - 8} more", file=sys.stderr)
        return 1

    path = args.receipt or (root / DEFAULT_RECEIPT)
    if not path.is_file():
        print(
            f"defect_gate: missing receipt at {path}\n"
            "Run the defect-gate skill, write the receipt, then re-validate.",
            file=sys.stderr,
        )
        return 1

    try:
        data = _load(path)
    except (OSError, json.JSONDecodeError, ValueError) as e:
        print(f"defect_gate: cannot read receipt: {e}", file=sys.stderr)
        return 1

    # P2 提示：宣称完成前打印改动面规范清单（非阻塞）+ 敏感面路径
    tip_paths: Optional[List[str]] = None
    try:
        from norm_checklist_for_diff import (  # type: ignore
            changed_paths,
            format_human,
            match_norms,
        )

        tip_paths = changed_paths(base=args.base)
        tip_hits = match_norms(tip_paths)
        if tip_hits:
            print(format_human(tip_hits, tip_paths), file=sys.stderr)
    except Exception:  # noqa: BLE001
        tip_paths = None

    ok, errors, warnings = validate_receipt(
        data,
        expect_diff=expect_diff,
        expect_merge_base=merge_base,
        allow_fail=args.allow_fail,
        norm_strict=norm_strict,
        changed_paths=tip_paths,
        sensitive_strict=sensitive_strict,
    )
    for w in warnings:
        print(f"defect_gate: WARNING {w}", file=sys.stderr)

    if ok and str(data.get("status")).lower() == "pass":
        ncp = data.get("norm_checklist_pass", "«missing»")
        agp = data.get("arch_guard_pass", "«missing»")
        print(
            f"defect_gate: PASS diff={expect_diff[:12]} "
            f"merge_base={merge_base[:12]} receipt={path} "
            f"norm_checklist_pass={ncp} arch_guard_pass={agp}"
        )
        return 0

    print(f"defect_gate: FAIL receipt={path}", file=sys.stderr)
    for err in errors:
        print(f"  - {err}", file=sys.stderr)
    if args.allow_fail and str(data.get("status")).lower() == "fail" and not any(
        e.startswith("receipt status=fail") for e in errors
    ):
        # well-formed fail receipt for reporting
        remaining = [e for e in errors if e != "receipt status=fail — fix findings before PR/push"]
        if not remaining:
            print("defect_gate: well-formed FAIL receipt (not unlock)", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
