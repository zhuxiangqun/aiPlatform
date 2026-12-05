"""agent 路径 PatternCache.store 须用用户 query，禁用 execution_id 当 query。"""
from __future__ import annotations

import ast
from pathlib import Path


def test_agent_pattern_store_uses_query_not_execution_id():
    path = (
        Path(__file__).resolve().parents[3]
        / "harness"
        / "integration"
        / "agent.py"
    )
    src = path.read_text(encoding="utf-8")
    # 防回归：禁止 store("default", execution_id, ...) 形式
    assert 'store("default", execution_id' not in src
    assert "pcache.store(" in src or "await pcache.store(" in src
    tree = ast.parse(src)
    found_kw_query = False
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = ""
        if isinstance(func, ast.Attribute):
            name = func.attr
        if name != "store":
            continue
        # 仅看 pattern_cache 附近：有 query= 关键字
        for kw in node.keywords:
            if kw.arg == "query":
                found_kw_query = True
    assert found_kw_query, "PatternCache.store must pass query= keyword"