#!/usr/bin/env python3
"""check_glossary_sync.py — 术语表（glossary.md）SSOT 同步守卫。

职责：
  - 解析 ``docs/reference/glossary.md`` **术语表格**（列：术语|别名|释义|备注）；
  - 兼容残留的 ``###`` 词条标题；
  - 检查 ``<!-- glossary-need: Term -->`` 是否已有解释；
  - 对变更文档做启发式候选词扫描（WARNING；``--ci`` 默认关闭）；
  - ``suggest_skip`` / ``<!-- glossary-suggest: off -->`` 跳过高噪音路径；
  - ``--print-stubs`` 打印可粘贴的表格行草稿。

非目标：不做 NLP 全自动写定义；不替代人工审定词条正文。

用法::

  python3 scripts/check_glossary_sync.py --check
  python3 scripts/check_glossary_sync.py --changed
  python3 scripts/check_glossary_sync.py --changed --ci
  python3 scripts/check_glossary_sync.py --changed --suggest
  python3 scripts/check_glossary_sync.py --print-stubs
  python3 scripts/check_glossary_sync.py --list

退出码：0 通过；1 ``--ci`` 下存在硬违规（glossary-need 未定义 / 重复词条等）。
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple

WORKSPACE = Path(__file__).resolve().parents[1]
GLOSSARY = WORKSPACE / "docs" / "reference" / "glossary.md"
WATCH = WORKSPACE / "docs" / "reference" / "glossary_watch.yaml"

# <!-- glossary-need: Term --> 或多词用 | 或逗号分隔（不要用 /，因词条名常含 /）
NEED_RE = re.compile(
    r"<!--\s*glossary-need:\s*([^>]+?)\s*-->",
    re.IGNORECASE,
)
# ### Term（兼容旧体裁）
HEADING_RE = re.compile(r"^###\s+(.+?)\s*$", re.MULTILINE)
# 括号别名：Foo（Bar） / Foo (Bar)
ALIAS_IN_HEADING_RE = re.compile(
    r"^(.+?)\s*[（(]\s*(.+?)\s*[）)]\s*$",
)
# 术语表表头（须含「术语」与「释义」）
TERM_HEADER_RE = re.compile(r"^\|\s*术语\s*\|.*释义", re.IGNORECASE)
SEP_ROW_RE = re.compile(r"^\|[\s|:-]+\|\s*$")
SKIP_TERM_NAMES = frozenset(
    {
        "术语",
        "#",
        "对",
        "不要混淆",
        "机制",
        "作用",
        "组",
        "内容",
        "日期",
        "版本",
        "说明",
    }
)
# 候选：行内 `PascalCase` / `snake_case` 专名（排除过短与纯路径）
BACKTICK_RE = re.compile(r"`([A-Za-z][A-Za-z0-9_/.-]{2,64})`")
# **中文或英文专名**
BOLD_RE = re.compile(r"\*\*([^*]{2,40})\*\*")

SKIP_DIR_PARTS = {
    "archive",
    "node_modules",
    ".git",
    "__pycache__",
}

# 文件头关闭启发式建议：<!-- glossary-suggest: off -->
SUGGEST_OFF_RE = re.compile(
    r"<!--\s*glossary-suggest:\s*off\s*-->",
    re.IGNORECASE,
)

# 状态/进度类 Markdown：专名密度高，启发式建议噪音大（仍检查 glossary-need）
DEFAULT_SUGGEST_SKIP_GLOBS = (
    "**/ARCHITECTURE_STATUS.md",
    "**/ARCHITECTURE_STATUS*.md",
    "docs/architecture/plans/harness-os-infra-managed-agents.md",
)


@dataclass
class GlossaryIndex:
    """术语表索引：规范名 → 别名集合；以及小写查找表。"""

    canonical: Dict[str, Set[str]] = field(default_factory=dict)
    lookup: Dict[str, str] = field(default_factory=dict)  # lower → canonical

    def add(self, name: str, aliases: Optional[Iterable[str]] = None) -> None:
        """登记一条规范名及其别名。

        Args:
            name: 规范显示名（表格「术语」列或 ### 主名）。
            aliases: 可选别名列表。
        """
        key = name.strip()
        if not key:
            return
        bucket = self.canonical.setdefault(key, set())
        self.lookup[key.lower()] = key
        for a in aliases or []:
            a = a.strip()
            if not a:
                continue
            bucket.add(a)
            self.lookup[a.lower()] = key

    def resolve(self, term: str) -> Optional[str]:
        """若已定义则返回规范名，否则 None。

        Args:
            term: 待解析词（含别名或完整标题）。
        """
        t = term.strip().strip("`")
        if not t:
            return None
        hit = self.lookup.get(t.lower())
        if hit:
            return hit
        main, aliases = _split_heading(t)
        hit = self.lookup.get(main.lower())
        if hit:
            return hit
        for a in aliases:
            hit = self.lookup.get(a.strip("`").lower())
            if hit:
                return hit
        return None


def _split_heading(raw: str) -> Tuple[str, List[str]]:
    """从标题或术语单元格解析主名与别名。

    Args:
        raw: 术语字符串。
    """
    raw = re.sub(r"\s*\{#[^}]+\}\s*$", "", raw).strip()
    m = ALIAS_IN_HEADING_RE.match(raw)
    if m:
        return m.group(1).strip(), [m.group(2).strip()]
    if " / " in raw:
        parts = [p.strip() for p in raw.split(" / ") if p.strip()]
        if len(parts) >= 2:
            return parts[0], parts[1:]
    return raw, []


def _split_alias_cell(cell: str) -> List[str]:
    """拆分表格「别名」列（逗号/中文逗号/斜杠）。

    Args:
        cell: 别名单元格。
    """
    if not cell or cell in {"—", "-", "–", "/"}:
        return []
    parts = re.split(r"[,，;/]", cell)
    return [p.strip().strip("`") for p in parts if p.strip()]


def _parse_table_row(line: str) -> Optional[List[str]]:
    """解析 Markdown 表行单元格。

    Args:
        line: 以 | 开头的行。
    """
    s = line.strip()
    if not s.startswith("|"):
        return None
    if SEP_ROW_RE.match(s):
        return None
    cols = [c.strip() for c in s.strip("|").split("|")]
    return cols


def load_glossary(path: Path = GLOSSARY) -> GlossaryIndex:
    """解析 glossary.md：优先术语表格，其次 ### 标题。

    Args:
        path: 术语表路径。
    """
    idx = GlossaryIndex()
    if not path.exists():
        return idx
    lines = path.read_text(encoding="utf-8").splitlines()
    in_term_table = False
    for line in lines:
        if TERM_HEADER_RE.match(line.strip()):
            in_term_table = True
            continue
        if in_term_table:
            if not line.strip().startswith("|"):
                in_term_table = False
            else:
                cols = _parse_table_row(line)
                if not cols or len(cols) < 3:
                    continue
                term = cols[0].strip().strip("`")
                if not term or term in SKIP_TERM_NAMES:
                    continue
                aliases = _split_alias_cell(cols[1] if len(cols) > 1 else "")
                main, extra = _split_heading(term)
                idx.add(main, aliases + extra)
                if main != term:
                    idx.add(term, [main])
                continue
        # 兼容旧 ### 词条（维护规则下的 ### 同步机制 等会进表——用前缀过滤）
        m = re.match(r"^###\s+(.+?)\s*$", line)
        if m:
            title = m.group(1).strip()
            if title.startswith("附录") or title.startswith("实时同步"):
                continue
            main, aliases = _split_heading(title)
            idx.add(main, aliases)
    return idx


def load_suggest_skip_globs(path: Path = WATCH) -> List[str]:
    """从 glossary_watch.yaml 读取 suggest_skip 列表（fnmatch）。

    Args:
        path: glossary_watch.yaml 路径。
    """
    globs: List[str] = list(DEFAULT_SUGGEST_SKIP_GLOBS)
    if not path.exists():
        return globs
    # 极简解析 suggest_skip: 列表（避免强依赖 PyYAML）
    in_skip = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("#") or not line.strip():
            continue
        if re.match(r"^suggest_skip:\s*$", line):
            in_skip = True
            continue
        if in_skip:
            if re.match(r"^[A-Za-z_][\w-]*\s*:", line) and not line.startswith(" "):
                in_skip = False
                continue
            m = re.match(r"^\s*-\s+(.+?)\s*$", line)
            if m:
                s = m.group(1).strip().strip("\"'")
                if s:
                    globs.append(s)
    return globs


def should_skip_suggest(path: Path, globs: List[str], text: str) -> bool:
    """是否跳过该文件的启发式候选扫描。

    Args:
        path: Markdown 路径。
        globs: fnmatch 模式（相对 WORKSPACE）。
        text: 文件正文（查 glossary-suggest: off）。
    """
    if SUGGEST_OFF_RE.search(text[:4000] if text else ""):
        return True
    try:
        rel = str(path.resolve().relative_to(WORKSPACE.resolve())).replace("\\", "/")
    except ValueError:
        rel = str(path).replace("\\", "/")
    import fnmatch

    for g in globs:
        g_norm = g.replace("\\", "/")
        if fnmatch.fnmatch(rel, g_norm) or fnmatch.fnmatch(path.name, g_norm):
            return True
    return False


def load_watch_aliases(path: Path = WATCH) -> Dict[str, str]:
    """加载 watch 文件：alias → canonical（极简 YAML 子集）。

    Args:
        path: glossary_watch.yaml 路径。

    Returns:
        别名到规范名的映射；文件缺失则空字典。
    """
    if not path.exists():
        return {}
    out: Dict[str, str] = {}
    # 极简解析：aliases:\n  Foo: Bar  （避免强依赖 PyYAML）
    in_aliases = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip().startswith("#") or not line.strip():
            continue
        if re.match(r"^aliases:\s*$", line):
            in_aliases = True
            continue
        if in_aliases:
            if re.match(r"^[A-Za-z_]+\s*:", line) and not line.startswith(" "):
                # 下一顶层键
                in_aliases = False
                continue
            m = re.match(r"^\s+([^:#]+):\s*(.+?)\s*$", line)
            if m:
                out[m.group(1).strip()] = m.group(2).strip().strip("\"'")
    return out


def merge_watch(idx: GlossaryIndex, aliases: Dict[str, str]) -> List[str]:
    """把 watch 别名并入索引；若规范名不存在则记为错误。

    Args:
        idx: 术语索引。
        aliases: alias → canonical（可为完整标题或解析后的主名）。

    Returns:
        错误消息列表。
    """
    errors: List[str] = []
    for alias, canon in aliases.items():
        resolved = idx.resolve(canon)
        if resolved is None:
            # 允许 watch 右侧写完整 ### 标题，再按标题规则拆主名
            main, _ = _split_heading(canon)
            resolved = idx.resolve(main)
        if resolved is None:
            errors.append(
                f"glossary_watch.yaml: 别名 `{alias}` → `{canon}`，"
                f"但 glossary.md 无对应术语行"
            )
            continue
        idx.add(resolved, [alias])
    return errors


def iter_doc_files(roots: Iterable[Path]) -> List[Path]:
    """枚举待扫描 Markdown。

    Args:
        roots: 文件或目录列表。
    """
    files: List[Path] = []
    for root in roots:
        if root.is_file() and root.suffix.lower() == ".md":
            files.append(root)
            continue
        if not root.is_dir():
            continue
        for p in root.rglob("*.md"):
            parts = set(p.parts)
            if parts & SKIP_DIR_PARTS:
                continue
            if p.resolve() == GLOSSARY.resolve():
                continue
            files.append(p)
    return sorted(set(files))


def git_changed_md(staged_only: bool = True) -> List[Path]:
    """列出 git 变更的 Markdown 路径。

    Args:
        staged_only: True 仅 staged；False 含工作区未暂存。
    """
    cmds = [["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR"]]
    if not staged_only:
        cmds.append(["git", "diff", "--name-only", "--diff-filter=ACMR"])
        cmds.append(["git", "ls-files", "--others", "--exclude-standard"])
    paths: Set[Path] = set()
    for cmd in cmds:
        try:
            out = subprocess.check_output(cmd, cwd=WORKSPACE, text=True, stderr=subprocess.DEVNULL)
        except (subprocess.CalledProcessError, FileNotFoundError):
            continue
        for line in out.splitlines():
            line = line.strip()
            if line.endswith(".md"):
                paths.add(WORKSPACE / line)
    return sorted(p for p in paths if p.exists())


def find_needs(text: str) -> List[str]:
    """提取 glossary-need 标记中的词。

    Args:
        text: Markdown 正文。
    """
    found: List[str] = []
    for m in NEED_RE.finditer(text):
        raw = m.group(1).strip()
        for part in re.split(r"[|,]", raw):
            part = part.strip()
            if part:
                found.append(part)
    return found


def suggest_candidates(text: str, idx: GlossaryIndex) -> List[str]:
    """启发式扫描未登记候选词（仅建议）。

    Args:
        text: Markdown 正文。
        idx: 已有索引。
    """
    cands: Set[str] = set()
    for m in BACKTICK_RE.finditer(text):
        tok = m.group(1)
        if "/" in tok and tok.count("/") >= 2:
            continue
        if tok.endswith(".md") or tok.endswith(".py"):
            continue
        if idx.resolve(tok):
            continue
        # 高信号：含大写驼峰或已知前缀
        if re.search(r"[A-Z].*[A-Z]|_|sys_|AIPLAT_", tok):
            cands.add(tok)
    for m in BOLD_RE.finditer(text):
        tok = m.group(1).strip()
        if len(tok) < 2 or len(tok) > 40:
            continue
        if idx.resolve(tok):
            continue
        # 中文术语或短英文专名
        if re.search(r"[\u4e00-\u9fff]", tok) or re.match(r"^[A-Z][A-Za-z0-9]+$", tok):
            cands.add(tok)
    return sorted(cands)


def stub_markdown(term: str) -> str:
    """生成可粘贴的表格行草稿。

    Args:
        term: 术语名。
    """
    return f"| {term} | | （待补）一句话释义 | |"


def run_check(
    files: List[Path],
    idx: GlossaryIndex,
    *,
    suggest: bool,
    suggest_skip_globs: Optional[List[str]] = None,
) -> Tuple[List[str], List[str], List[str]]:
    """对文件列表执行 need 检查与可选建议。

    Args:
        files: 待扫 Markdown。
        idx: 术语索引。
        suggest: 是否输出启发式候选。
        suggest_skip_globs: 跳过启发式的路径 glob（仍检查 glossary-need）。

    Returns:
        (hard_errors, warnings, missing_terms_for_stubs)
    """
    hard: List[str] = []
    warn: List[str] = []
    missing: List[str] = []
    skip_globs = suggest_skip_globs if suggest_skip_globs is not None else load_suggest_skip_globs()
    skipped_suggest = 0
    for path in files:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            warn.append(f"{path}: 无法读取 ({exc})")
            continue
        try:
            rel = path.relative_to(WORKSPACE)
        except ValueError:
            rel = path
        for term in find_needs(text):
            if idx.resolve(term) is None:
                hard.append(f"{rel}: glossary-need `{term}` 未在 glossary.md 定义")
                missing.append(term)
        if suggest:
            if should_skip_suggest(path, skip_globs, text):
                skipped_suggest += 1
                continue
            for c in suggest_candidates(text, idx):
                warn.append(f"{rel}: 候选未登记术语 `{c}`（若为专名请写入 glossary 或加 glossary-need）")
    if skipped_suggest and suggest:
        warn.append(
            f"（已跳过 {skipped_suggest} 个高噪音 Markdown 的启发式建议；"
            f"仍检查 glossary-need。显式扫描请加 --suggest 且去掉 suggest_skip）"
        )
    return hard, warn, sorted(set(missing))


def main(argv: Optional[List[str]] = None) -> int:
    """CLI 入口。

    Args:
        argv: 可选参数列表；默认 sys.argv[1:]。
    """
    parser = argparse.ArgumentParser(description="Glossary SSOT sync checker")
    parser.add_argument("--check", action="store_true", help="仅校验术语表可解析 + watch 一致性")
    parser.add_argument("--changed", action="store_true", help="扫描 git staged（可用 --unstaged 扩）")
    parser.add_argument("--unstaged", action="store_true", help="与 --changed 联用：含未暂存变更")
    parser.add_argument("--scan", nargs="*", default=None, help="扫描指定路径（默认 docs/）")
    parser.add_argument("--suggest", action="store_true", help="启发式候选词 WARNING")
    parser.add_argument(
        "--no-suggest",
        action="store_true",
        help="关闭启发式建议（--ci 默认关闭；与 --suggest 互斥时以本项为准）",
    )
    parser.add_argument("--print-stubs", action="store_true", help="打印缺失词条 Markdown 草稿")
    parser.add_argument("--list", action="store_true", help="列出已定义规范名")
    parser.add_argument("--ci", action="store_true", help="硬违规时 exit 1（默认不打印启发式建议）")
    args = parser.parse_args(argv)

    if not GLOSSARY.exists():
        print(f"❌ 缺少术语表: {GLOSSARY.relative_to(WORKSPACE)}")
        return 1

    idx = load_glossary()
    watch_errs = merge_watch(idx, load_watch_aliases())
    hard: List[str] = list(watch_errs)
    warn: List[str] = []

    if len(idx.canonical) < 1:
        hard.append("glossary.md 未解析到任何 ### 词条")

    # 重复检测：术语表「术语」列主名
    text = GLOSSARY.read_text(encoding="utf-8")
    seen: Set[str] = set()
    in_term_table = False
    for line in text.splitlines():
        if TERM_HEADER_RE.match(line.strip()):
            in_term_table = True
            continue
        if not in_term_table:
            continue
        if not line.strip().startswith("|"):
            in_term_table = False
            continue
        cols = _parse_table_row(line)
        if not cols:
            continue
        term = cols[0].strip().strip("`")
        if not term or term in SKIP_TERM_NAMES:
            continue
        main, _ = _split_heading(term)
        k = main.lower()
        if k in seen:
            hard.append(f"glossary.md 重复词条: {main}")
        seen.add(k)

    if args.list:
        for name in sorted(idx.canonical.keys(), key=lambda s: s.lower()):
            al = sorted(idx.canonical[name])
            extra = f"  (aliases: {', '.join(al)})" if al else ""
            print(f"  {name}{extra}")
        print(f"\n共 {len(idx.canonical)} 条")

    files: List[Path] = []
    if args.changed:
        files = git_changed_md(staged_only=not args.unstaged)
        # 交互发现才开 suggest；--ci / --no-suggest 保持安静（硬拦 glossary-need）
        if files and not args.suggest and not args.ci and not args.no_suggest:
            args.suggest = True
    elif args.scan is not None:
        roots = [WORKSPACE / p for p in args.scan] if args.scan else [WORKSPACE / "docs"]
        files = iter_doc_files(roots)
        if args.scan == [] or args.scan is not None:
            pass
    elif args.check and not args.print_stubs:
        files = []
    elif not args.list and not args.check:
        # 默认：check + changed（若在 git 仓库）
        files = git_changed_md(staged_only=True)
        if files and not args.ci and not args.no_suggest:
            args.suggest = True
        args.check = True

    if args.no_suggest:
        args.suggest = False

    missing: List[str] = []
    if files:
        h2, w2, missing = run_check(
            files,
            idx,
            suggest=args.suggest,
            suggest_skip_globs=load_suggest_skip_globs(),
        )
        hard.extend(h2)
        warn.extend(w2)

    if args.print_stubs:
        # 合并 need 缺失 + 可选：watch 指向缺失已在 hard
        terms = missing
        if not terms and files:
            # 仅 stubs：从 warn 候选抽
            terms = []
        for t in sorted(set(terms)):
            print(stub_markdown(t))
            print()

    if args.check or args.changed or args.scan is not None or hard or warn:
        print(f"📖 glossary: {len(idx.canonical)} 条已定义 @ {GLOSSARY.relative_to(WORKSPACE)}")
        if files:
            print(f"🔎 扫描 {len(files)} 个 Markdown 文件")
        warn_limit = 10 if args.ci else 50
        for w in warn[:warn_limit]:
            print(f"  ⚠️  {w}")
        if len(warn) > warn_limit:
            print(f"  ⚠️  …另有 {len(warn) - warn_limit} 条建议（交互扫描可去掉 --ci 或加 --suggest）")
        for e in hard:
            print(f"  ❌ {e}")

    if hard:
        print("\n修复：在 docs/reference/glossary.md 增补 ### 词条；"
              "或去掉错误的 <!-- glossary-need: … -->；"
              "草稿：python3 scripts/check_glossary_sync.py --changed --print-stubs")
        if args.ci:
            return 1
        print("（未加 --ci：不阻断，仅报告）")
        return 0

    if not hard and (args.check or args.changed or args.list or args.scan is not None):
        print("✅ glossary 同步检查通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())
