#!/usr/bin/env python3
"""
Auto-register new public symbols to capability_registry.yaml.

Scans git diff for new Python/TypeScript files, extracts public symbols
(functions, classes, components, hooks), and appends them to the
correct domain section in core/capability_registry.yaml.

Usage:
    python3 scripts/auto_register_capability.py --check        # dry-run；有未登记或域名表无效则 exit 1
    python3 scripts/auto_register_capability.py --check-only   # 同 --check（cap check 兼容）
    python3 scripts/auto_register_capability.py --auto         # 写入 registry 并更新 caps_count
    python3 scripts/auto_register_capability.py --force        # 同 --auto
"""
from __future__ import annotations

import os
import re
import ast
import sys
import yaml
import subprocess
from pathlib import Path
from datetime import date

WORKSPACE = Path(__file__).resolve().parent.parent
REGISTRY = WORKSPACE / "aiPlat-core" / "core" / "capability_registry.yaml"
DOMAIN_MAP_PATH = WORKSPACE / "scripts" / "registry_domain_map.yaml"


# ════════════════════════════════════════════════════════════
# Domain mapping
# ════════════════════════════════════════════════════════════

def load_domain_map() -> list[tuple[str, str]]:
    """Load path → domain mappings, sorted by specificity (longest first)."""
    if DOMAIN_MAP_PATH.exists():
        with open(DOMAIN_MAP_PATH) as f:
            data = yaml.safe_load(f)
        mapping = data.get("mapping", [])
        # Sort by pattern length descending (more specific paths first)
        mapping.sort(key=lambda x: len(x["pattern"]), reverse=True)
        return [(m["pattern"], m["domain"]) for m in mapping]
    return []


def registry_domain_ids() -> set[str]:
    """capability_registry.yaml 里实际存在的 domain 键。"""
    data = yaml.safe_load(REGISTRY.read_text(encoding="utf-8"))
    domains = data.get("domains") or {}
    return {k for k, v in domains.items() if isinstance(v, dict)}


def validate_domain_map() -> list[str]:
    """映射域名必须落在 registry 已有 domain；空 pattern 禁止。

    Returns:
        错误串列表；空表示通过。
    """
    known = registry_domain_ids()
    errors: list[str] = []
    for pattern, domain in load_domain_map():
        if not (pattern or "").strip():
            errors.append(f"empty pattern → {domain}（禁止兜底虚构域）")
            continue
        if domain not in known:
            errors.append(f"pattern {pattern!r} → unknown domain {domain!r}")
    return errors


def map_file_to_domain(filepath: str) -> str | None:
    """路径 → registry domain。无匹配返回 None（禁止静默丢进不存在的域）。

    Args:
        filepath: 仓库相对路径。
    """
    rel = filepath
    for prefix in ["aiPlat-core/", "aiPlat-infra/", "aiPlat-platform/",
                    "aiPlat-management/"]:
        if rel.startswith(prefix):
            rel = rel[len(prefix):]
            break

    mappings = load_domain_map()
    for pattern, domain in mappings:
        if pattern and pattern in rel:
            return domain
    return None


# ════════════════════════════════════════════════════════════
# Symbol extraction
# ════════════════════════════════════════════════════════════

class Symbol:
    """Symbol。"""
    def __init__(self, name: str, type_: str, signature: str, module: str):
        """初始化。

        Args:
            name: name 参数。
            type_: type_ 参数。
            signature: signature 参数。
            module: module 参数。
        """
        self.name = name
        self.type = type_
        self.signature = signature
        self.module = module


def extract_python_symbols(full_path: Path, rel_path: str) -> list[Symbol]:
    """Extract public top-level symbols from a Python file.

    Args:
        full_path: full_path 参数。
        rel_path: rel_path 参数。
    """
    try:
        with open(full_path) as f:
            source = f.read()
    except Exception:
        return []

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    symbols = []
    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            name = node.name
            if name.startswith("_"):
                continue
            sig = _extract_signature_py(node)
            type_ = "function"
            symbols.append(Symbol(name, type_, sig, rel_path))

        elif isinstance(node, ast.ClassDef):
            name = node.name
            if name.startswith("_"):
                continue
            # Determine class type from bases/decorators
            type_ = "class"
            for base in node.bases:
                if isinstance(base, ast.Name):
                    if base.id in ("BaseModel",):
                        type_ = "pydantic_model"
                    elif base.id in ("Enum", "IntEnum", "StrEnum"):
                        type_ = "enum"

            has_dataclass = any(
                isinstance(d, ast.Name) and d.id == "dataclass"
                for d in node.decorator_list
            )
            if has_dataclass:
                type_ = "dataclass"

            sig = _extract_class_sig_py(node)
            symbols.append(Symbol(name, type_, sig, rel_path))

    return symbols


def _extract_signature_py(node: ast.FunctionDef | ast.AsyncFunctionDef) -> str:
    """Extract signature from function docstring or args."""
    # Try docstring first line
    if (isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)):
        doc = ast.literal_eval(node.body[0].value) if isinstance(node.body[0].value, ast.Constant) else node.body[0].value.s
        first_line = doc.strip().split("\n")[0].strip()
        if first_line:
            return first_line[:80]

    # Fallback: list arg names
    args = [a.arg for a in node.args.args if a.arg != "self"]
    return f"{node.name}({', '.join(args[:4])})"


def _extract_class_sig_py(node: ast.ClassDef) -> str:
    """Extract class signature from docstring."""
    if (isinstance(node.body[0], ast.Expr)
            and isinstance(node.body[0].value, ast.Constant)):
        doc = ast.literal_eval(node.body[0].value) if isinstance(node.body[0].value, ast.Constant) else node.body[0].value.s
        first_line = doc.strip().split("\n")[0].strip()
        if first_line:
            return first_line[:80]

    # Fallback: count public methods
    methods = [m.name for m in node.body
               if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))
               and not m.name.startswith("_")]
    return ", ".join(methods[:4]) if methods else node.name


def extract_ts_symbols(full_path: Path, rel_path: str) -> list[Symbol]:
    """Extract exported symbols from a TypeScript/TSX file.

    Args:
        full_path: full_path 参数。
        rel_path: rel_path 参数。
    """
    try:
        with open(full_path) as f:
            source = f.read()
    except Exception:
        return []

    symbols = []
    basename = full_path.stem

    # export default function ComponentName
    for m in re.finditer(r'export\s+default\s+function\s+(\w+)', source):
        name = m.group(1)
        if name.startswith("_"): continue
        sig = _find_ts_description(source, name)
        symbols.append(Symbol(name, "component", sig, rel_path))

    # export default function (anonymous) → use filename
    if re.search(r'export\s+default\s+function\s*\(', source):
        name = _pascal_case(basename)
        if not name.startswith("_"):
            sig = _find_ts_description(source, basename)
            symbols.append(Symbol(name, "component", sig, rel_path))

    # export function / export async function
    for m in re.finditer(r'export\s+(?:async\s+)?function\s+(\w+)', source):
        name = m.group(1)
        if name.startswith("_"): continue
        type_ = "hook" if name.startswith("use") else "function"
        sig = _find_ts_description(source, name)
        symbols.append(Symbol(name, type_, sig, rel_path))

    # export const Xyz: React.FC = / export const Xyz = () =>
    for m in re.finditer(r'export\s+const\s+(\w+)(?:\s*:\s*React\.FC)?\s*=\s*(?:\(|\()', source):
        name = m.group(1)
        if name.startswith("_"): continue
        type_ = "hook" if name.startswith("use") else "component"
        sig = _find_ts_description(source, name)
        symbols.append(Symbol(name, type_, sig, rel_path))

    return symbols


def _find_ts_description(source: str, name: str) -> str:
    """Try to find a comment description near the symbol."""
    # Look for JSDoc or inline comment
    patterns = [
        rf'\/\*\*?\s*\n?\s*\*?\s*(.+?)\s*\*\/\s*(?:export\s+)?.*?{name}',
        rf'\/\/\s*(.+?)\n\s*(?:export\s+)?.*?{name}',
    ]
    for pat in patterns:
        m = re.search(pat, source, re.DOTALL)
        if m:
            return m.group(1).strip()[:80]
    return name


def _pascal_case(s: str) -> str:
    """kebab-case or snake_case → PascalCase."""
    return "".join(w.capitalize() for w in re.split(r'[-_]', s))


# ════════════════════════════════════════════════════════════
# Registry I/O (text-based — preserves formatting, comments)
# ════════════════════════════════════════════════════════════

def read_registry_lines() -> list[str]:
    """read_registry_lines。
    """
    with open(REGISTRY) as f:
        return f.readlines()


def write_registry_lines(lines: list[str]) -> None:
    """write_registry_lines。

    Args:
        lines: lines 参数。
    """
    with open(REGISTRY, "w") as f:
        f.writelines(lines)


def is_already_registered(lines: list[str], symbol: str, module: str) -> bool:
    """Check if symbol is already listed (bare or with module metadata).

    Args:
        lines: lines 参数。
        symbol: symbol 参数。
        module: module 参数。
    """
    text = "".join(lines)
    # Bare symbol line is enough — avoid duplicate full entries under multi-line provides.
    sym_re = re.compile(r'-\s+symbol:\s+[\'"]?' + re.escape(symbol) + r'[\'"]?\s*$', re.MULTILINE)
    if not sym_re.search(text):
        return False
    # If any occurrence already pins this module nearby, definitely registered.
    mod_re = re.compile(r'module:\s+[\'"]?' + re.escape(module) + r'[\'"]?\s*$')
    for m in sym_re.finditer(text):
        nearby = text[m.end():m.end() + 300]
        if mod_re.search(nearby):
            return True
    # Symbol name present (even without module) → treat as registered.
    return True


def find_domain_insertion_point(lines: list[str], domain_key: str) -> int | None:
    """Find line index to insert new provides entries in a domain.

    Args:
        lines: lines 参数。
        domain_key: domain_key 参数。
    """
    in_domain = False
    in_provides = False
    insert_after = -1
    provides_line = -1

    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == f"{domain_key}:":
            in_domain = True
            in_provides = False
            continue
        if in_domain and not in_provides and stripped == "provides:":
            in_provides = True
            provides_line = i
            continue
        if not in_provides:
            continue
        if stripped.startswith("- symbol:"):
            # End of this entry = after following indented continuation lines
            j = i + 1
            while j < len(lines):
                nxt = lines[j]
                ns = nxt.strip()
                if not ns or ns.startswith("#"):
                    j += 1
                    continue
                # Continuation fields are more-indented than "- symbol"
                if nxt.startswith("        ") or (nxt.startswith("      ") and not ns.startswith("- ")):
                    j += 1
                    continue
                break
            insert_after = j
        elif stripped in ("breaks:", "consumers_expected:") or (
            stripped.endswith(":")
            and not stripped.startswith("-")
            and not stripped.startswith("type:")
            and not stripped.startswith("signature:")
            and not stripped.startswith("module:")
            and not line.startswith(" ")
        ):
            # Left provides / domain
            break
        elif in_domain and not line.startswith(" ") and stripped.endswith(":") and stripped != f"{domain_key}:":
            break

    if insert_after >= 0:
        return insert_after
    if provides_line >= 0:
        return provides_line + 1
    return None


def _yaml_single_quoted(s: str) -> str:
    """YAML single-quoted scalar: escape ' as ''."""
    return "'" + s.replace("'", "''") + "'"


def add_symbol_text(lines: list[str], sym: Symbol, domain_key: str) -> bool:
    """Insert symbol entry into registry lines. Returns True if added.

    Args:
        lines: lines 参数。
        sym: sym 参数。
        domain_key: domain_key 参数。
    """
    idx = find_domain_insertion_point(lines, domain_key)
    if idx is None:
        return False

    module = sym.module
    indent = "      "
    sig = (sym.signature or sym.name)[:80].replace("`", "")
    entry_lines = [
        f"{indent}- symbol: {sym.name}\n",
        f"{indent}  type: {sym.type}\n",
        f"{indent}  signature: {_yaml_single_quoted(sig)}\n",
        f"{indent}  module: {module}\n",
    ]

    for i, line in enumerate(entry_lines):
        lines.insert(idx + i, line)
    return True


def bump_domain_caps_count(lines: list[str], domain_key: str, delta: int) -> None:
    """同步该域 caps_count，避免 --ci caps_count≠len(provides)。

    Args:
        lines: registry 行。
        domain_key: domains 下的键。
        delta: 增量。
    """
    if delta == 0:
        return
    in_domain = False
    for i, line in enumerate(lines):
        stripped = line.strip()
        if stripped == f"{domain_key}:":
            in_domain = True
            continue
        if not in_domain:
            continue
        if stripped.startswith("caps_count:"):
            m = re.search(r"caps_count:\s*(\d+)", line)
            if m:
                n = int(m.group(1)) + delta
                lines[i] = re.sub(r"caps_count:\s*\d+", f"caps_count: {n}", line, count=1)
            return
        if not line.startswith(" ") and stripped.endswith(":") and stripped != f"{domain_key}:":
            return


def update_registry_counts(lines: list[str], added: int) -> None:
    """Update header total_capabilities / generated_at.

    Args:
        lines: registry 行。
        added: 新增条数。
    """
    text = "".join(lines)
    if added > 0:
        m = re.search(r"total_capabilities:\s*(\d+)", text)
        if m:
            new_total = int(m.group(1)) + added
            text = re.sub(r"total_capabilities:\s*\d+", f"total_capabilities: {new_total}", text)
        today = date.today().strftime("%Y-%m-%d")
        text = re.sub(
            r"generated_at:\s*['\"]\d{4}-\d{2}-\d{2}['\"]",
            f'generated_at: "{today}"',
            text,
        )
    lines[:] = text.splitlines(True)


# ════════════════════════════════════════════════════════════
# File discovery
# ════════════════════════════════════════════════════════════

def get_new_files() -> list[str]:
    """仅本次提交 index 中新增的文件。未 track 的 WIP 不进 cap check。"""
    files = set()

    try:
        out = subprocess.check_output(
            ["git", "-C", str(WORKSPACE), "diff", "--cached", "--name-only",
             "--diff-filter=A"],
            text=True, timeout=5
        )
        files.update(f.strip() for f in out.split("\n") if f.strip())
    except Exception:
        pass

    skip_prefixes = ("tmp/", "docs/", ".venv/", "node_modules/")
    return sorted(
        f
        for f in files
        if not f.startswith(skip_prefixes)
        and (
            (f.endswith(".py") and "test" not in f.lower() and "__init__" not in f)
            or f.endswith((".tsx", ".ts"))
        )
    )


# ════════════════════════════════════════════════════════════
# Main
# ════════════════════════════════════════════════════════════

_CHECK_MODES = {"--check", "--check-only", "check"}
_WRITE_MODES = {"--auto", "auto-register", "--force"}


def main(argv: list[str] | None = None) -> int:
    """检查或写入 registry。--check 永不写盘。

    Args:
        argv: CLI 参数（不含脚本名）。
    """
    argv = list(argv if argv is not None else sys.argv[1:])
    mode = argv[0] if argv else "--check"
    check_only = mode in _CHECK_MODES or mode not in _WRITE_MODES
    if mode not in _CHECK_MODES and mode not in _WRITE_MODES:
        # 未知 flag 当 check，避免误写成 --check-only 却走写入
        check_only = True

    if not REGISTRY.exists():
        print("❌ capability_registry.yaml not found")
        return 1

    map_errors = validate_domain_map()
    if map_errors:
        print("❌ registry_domain_map.yaml 与 capability_registry domains 不对齐:")
        for e in map_errors:
            print(f"  - {e}")
        return 1

    known = registry_domain_ids()
    lines = read_registry_lines()
    new_files = get_new_files()
    pending: list[tuple[Symbol, str, str]] = []
    skipped = 0
    unmapped: list[str] = []

    for f in new_files:
        full = WORKSPACE / f
        if not full.exists():
            continue
        if f.endswith(".py"):
            symbols = extract_python_symbols(full, f)
        else:
            symbols = extract_ts_symbols(full, f)
        domain = map_file_to_domain(f)
        for sym in symbols:
            if is_already_registered(lines, sym.name, sym.module):
                skipped += 1
                continue
            if not domain or domain not in known:
                unmapped.append(f"{sym.name} | {f} | domain={domain!r}")
                continue
            pending.append((sym, domain, f))

    if unmapped:
        print("❌ 新符号无法映射到已有 registry domain（禁止静默丢弃）:")
        for row in unmapped[:30]:
            print(f"  - {row}")
        if check_only:
            return 1
        print("  --auto 拒绝写入，先补 registry_domain_map.yaml")
        return 1

    if check_only:
        if pending:
            print("❌ 未登记符号（cap auto-register / --auto；检查路径不写 YAML）:")
            for sym, domain, f in pending:
                print(f"  ➕ {sym.name:30s} | {sym.type:15s} | {domain:25s} | {f}")
            print(f"\n  {len(pending)} unregistered in {len(new_files)} new files")
            return 1
        print(f"✅ All new-file symbols registered (files={len(new_files)} skipped={skipped})")
        return 0

    added_by_domain: dict[str, int] = {}
    added = 0
    for sym, domain, f in pending:
        if add_symbol_text(lines, sym, domain):
            print(f"  ✅ {sym.name:30s} | {sym.type:15s} | {domain:25s} | {f}")
            added += 1
            added_by_domain[domain] = added_by_domain.get(domain, 0) + 1
        else:
            print(f"  ❌ insert failed {sym.name} → {domain} ({f})")
            return 1

    if added > 0:
        for domain, n in added_by_domain.items():
            bump_domain_caps_count(lines, domain, n)
        update_registry_counts(lines, added)
        write_registry_lines(lines)
        print(f"\n✅ Added {added} symbols, skipped {skipped} existing")
    else:
        print(f"\n✅ No new symbols to register (skipped {skipped} existing)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
