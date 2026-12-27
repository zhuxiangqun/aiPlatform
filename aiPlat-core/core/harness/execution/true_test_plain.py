"""测真报告大白话：把机器码理由/修复建议翻成用户可读中文。

非目标：不改 diagnostics/evidence 机器字段（一键修复仍靠 code 解析）。
读序：``humanize_true_test_reason`` / ``humanize_true_test_fix`` /
``humanize_true_test_bug_title``。
"""
from __future__ import annotations

import re
from typing import Any, List, Optional, Sequence


def _tok(part: str) -> str:
    return str(part or "").strip()


def _humanize_token(tok: str) -> Optional[str]:
    """单段机器码 → 大白话；无法识别则返回 None。"""
    t = _tok(tok)
    if not t:
        return None
    # 已是中文句子则原样保留
    if re.search(r"[\u4e00-\u9fff]", t) and ":" not in t[:24]:
        return t

    m = re.match(r"^no_platform_handler:(.+)$", t)
    if m:
        return f"平台找不到可执行能力「{m.group(1).strip()}」（没有对应实现）"

    m = re.match(r"^prompt_skill_skip_structured_asserts:(.+)$", t)
    if m:
        return f"「{m.group(1).strip()}」只是提示词技能，没法做字段级校验，本条已跳过"

    m = re.match(r"^prompt_only_skill_soft_pass:(.+)$", t)
    if m:
        return f"「{m.group(1).strip()}」是对话型技能，结构化断言已按软通过处理"

    m = re.match(r"^suggested_platform_skill:(.+)$", t)
    if m:
        return f"建议改用平台已有能力「{m.group(1).strip()}」"

    m = re.match(r"^suggested:(.+)$", t)
    if m:
        return f"建议改用「{m.group(1).strip()}」"

    m = re.match(r"^unknown_platform_assert:(.+)$", t)
    if m:
        typ = m.group(1).strip()
        if typ in ("platform.result.contains", "platform.result.contains".lower()):
            return "测试写了平台还不认识的检查「结果应包含某内容」，无法按预期做拒绝校验"
        return f"测试写了平台还不认识的检查「{typ}」，无法执行"

    m = re.match(r"^missing:(.+)$", t)
    if m:
        return f"返回结果里缺少字段「{m.group(1).strip()}」"

    if t == "no_platform_handler":
        return "平台找不到对应的可执行能力"
    if t == "case_timeout":
        return "这条用例执行超时"
    if t == "empty_reply":
        return "技能没有返回有效内容"
    if t in ("missing_agent_app", "missing_skill"):
        return "缺少被测应用或技能，环境不完整，已跳过"
    if t == "invoke_failed":
        return "调用技能失败"
    if t.startswith("stage:") and (":ok" in t or "_ok:" in t or ":skill_bound:" in t):
        return None  # PASS 证据碎片，汇总时另处理
    if t in ("wizard_io:ok", "result_sections:ok"):
        return None
    if t.startswith("contains:") or t.startswith("field_eq:") or t.startswith("status_in:"):
        return None
    return None


def humanize_true_test_reason(blob: Any, *, failures: Any = None) -> str:
    """把 reason / evidence / failures 合成用户可读理由。

    Args:
        blob: 原始 reason 或 evidence 字符串。
        failures: 可选 failures 列表；优先于 blob 中的机器码。
    """
    parts: List[str] = []
    if isinstance(failures, (list, tuple)):
        for f in failures:
            h = _humanize_token(str(f))
            if h:
                parts.append(h)
            elif _tok(str(f)):
                # 未知码：尽量去掉前缀噪声
                raw = _tok(str(f))
                if re.search(r"[\u4e00-\u9fff]", raw):
                    parts.append(raw)
                else:
                    parts.append(f"检查未通过（{raw}）")
    text = str(blob or "").strip()
    if text and not parts:
        for seg in re.split(r"[;；]\s*", text):
            h = _humanize_token(seg)
            if h:
                parts.append(h)
            elif _tok(seg) and re.search(r"[\u4e00-\u9fff]", seg):
                parts.append(_tok(seg))
            elif _tok(seg) and not (
                seg.startswith("stage:")
                or seg in ("wizard_io:ok", "result_sections:ok")
                or seg.startswith("contains:")
                or seg.startswith("field_")
                or seg.startswith("status_in:")
                or seg.startswith("assert:")
            ):
                parts.append(f"检查未通过（{_tok(seg)}）")
    # 去重保序
    seen = set()
    out: List[str] = []
    for p in parts:
        if p not in seen:
            seen.add(p)
            out.append(p)
    if not out:
        if text and re.search(r"[\u4e00-\u9fff]", text) and "no_platform_handler" not in text:
            return text
        # PASS 证据多为 stage:…:ok 碎片
        if text and all(
            (
                s.startswith("stage:")
                or s in ("wizard_io:ok", "result_sections:ok")
                or s.startswith("contains:")
                or s.startswith("field_")
                or s.startswith("status_in:")
                or s.startswith("assert:")
                or not s
            )
            for s in re.split(r"[;；]\s*", text)
        ):
            return "检查通过"
        return "暂无说明"
    return "；".join(out[:6])


def humanize_true_test_bug_title(title: Any, *, skill: str = "") -> str:
    """Bug 标题大白话。

    Args:
        title: 原始标题。
        skill: 可选技能名。
    """
    t = str(title or "").strip()
    m = re.match(r"^平台无 handler:\s*(.+)$", t, re.I)
    if m:
        return f"缺少可执行能力「{m.group(1).strip()}」"
    m = re.match(r"^测真未通过:\s*(.+)$", t)
    if m:
        return f"测真未通过（{m.group(1).strip()}）"
    if skill and "handler" in t.lower():
        return f"缺少可执行能力「{skill}」"
    return t or "未命名问题"


def humanize_true_test_fix(
    *,
    execution: Any = None,
    failures: Any = None,
    evidence: Any = None,
    skill: str = "",
    suggested: str = "",
    diagnostic: str = "",
) -> str:
    """生成大白话修复建议（供 suggested_fix / improvements）。

    Args:
        execution: 执行类型 platform_check / skill_invoke / …
        failures: 失败码列表。
        evidence: 原始 evidence。
        skill: 发明技能名（no_platform_handler）。
        suggested: 建议映射到的平台技能。
        diagnostic: diagnostic 码。
    """
    exec_k = str(execution or "").strip().lower()
    fail_list: Sequence[Any] = failures if isinstance(failures, (list, tuple)) else []
    fail_blob = " ".join(str(x) for x in fail_list) + " " + str(evidence or "")
    sk = str(skill or "").strip()
    sug = str(suggested or "").strip()
    diag = str(diagnostic or "").strip()

    if not sk:
        m = re.search(r"no_platform_handler:([^\s;]+)", fail_blob)
        if m:
            sk = m.group(1)
    if not sug:
        m = re.search(r"suggested_platform_skill:([^\s;]+)", fail_blob)
        if m:
            sug = m.group(1)

    if (
        diag == "agent_as_skill"
        or "agent_as_skill" in fail_blob
        or "agent-as-skill" in fail_blob
    ):
        return (
            f"用例把 Agent「{sk or '编排 Agent'}」当成了 Skill 去调。"
            "请改成 skill_routing 里的 ingress Skill（勿用 Agent 名），或一键改写用例后重测；"
            "不要重跑 Agent 工程师。"
        )
    if diag == "no_platform_handler" or "no_platform_handler" in fail_blob or sk:
        if "agent_as_skill" in fail_blob:
            return (
                f"用例把 Agent「{sk or '编排 Agent'}」当成了 Skill 去调。"
                "请改成 skill_routing 的 Skill 名（ingress），再重测。"
            )
        if sug:
            return (
                f"「{sk or '该技能'}」不是平台已有的可执行能力。"
                f"请改成「{sug}」，或让 Agent 工程师按平台目录规范重新生成后再测。"
            )
        return (
            f"「{sk or '该技能'}」不是平台已有的可执行能力。"
            "请改成平台 catalog 标准名，或让 Agent 工程师打开技能名规范化后重跑。"
        )

    if any("unknown_platform_assert" in str(x) for x in fail_list) or "unknown_platform_assert" in fail_blob:
        return (
            "测试用例写了平台还不支持的检查项（例如「结果应包含某字段」）。"
            "请让测试经理改成平台认识的检查（如拦截内网链接、限制文件大小），或重生用例后再测。"
        )

    if exec_k == "platform_check":
        return "平台侧校验未通过。请核对接线与防护规则（链接安全、上传大小/类型等），修好后重跑测真。"
    if exec_k == "page_smoke":
        return "页面组件或技能绑定不对。请检查前端页面与技能路由是否一致，修好后重跑。"
    if exec_k in ("skill_invoke", "conversation"):
        return "技能调用结果不符合预期。请检查对应技能实现与返回字段，修好后重跑测真。"
    if "case_timeout" in fail_blob:
        return "单条用例超时。请简化步骤、检查模型/服务是否卡住，再重跑。"
    if fail_list or fail_blob.strip():
        return f"按测真失败原因修复后重跑。具体：{humanize_true_test_reason(evidence, failures=fail_list)}"
    return "按测真失败原因修复对应能力或页面后重跑。"
