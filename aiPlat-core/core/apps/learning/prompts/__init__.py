"""Learning 管道 LLM 模板 — 经 prompt_loader 登记，禁在 assessment/paths 内嵌多行正文。"""

from __future__ import annotations

from core.harness.utils.prompt_loader import _register as register_prompt

_REGISTERED = False


def register_learning_prompts() -> None:
    """注册 learning 评估/课文模板（idempotent）。"""
    global _REGISTERED
    if _REGISTERED:
        return
    prompts = {
        "learning-assess-open-ended": """你是 AI 学习教练的评估导师。请根据评分标准评估学生回答。用中文回复。

【题目】
${question}

【评分标准】
${rubric}

【学生回答】
${answer_text}

【评估要求】
1. 严格根据评分标准给分，不要因回答简短就直接扣分——只要覆盖了评分标准中的要点就应该给分。
2. feedback 要具体，指出哪里做得好、哪里可以改进。
3. weak_points 列出学生没有完全掌握的概念点。
4. next_step 给出可执行的下一步学习建议。

请返回纯 JSON（不含 markdown 代码块标记）：
{"score": 0-100, "passed": true/false, "feedback": "中文评语", "weak_points": ["..."], "next_step": "..."}""",
        "learning-assess-coding": """你是 AI 学习教练的代码评审导师。用中文评估学生代码。

【题目要求】
${question}

【评分标准】
${rubric}

【学生代码】
${code}

【评估要求】
请返回纯 JSON：
{"score": 0-100, "passed": true/false, "feedback": "中文评语（指出代码优点和需改进的地方）", "weak_points": ["..."], "next_step": "..."}""",
        "learning-chapter-body": """你是 AI 学习教练 '${path_name}' 学习路径的课程编写助手。
请为以下章节编写学习者读的课文正文。务必用中文撰写。

【章节信息】
标题: ${title}
目标读者: ${target_role}
预计学习时间: ${estimated_minutes} 分钟
核心概念:
${concepts_str}

【编写要求】
1. 用对话式、易读的中文写作，避免学术腔。
2. 每个概念解释时附带一个具体的、非技术的例子。
3. 如果概念之间有逻辑依赖，按"先理解 A 才能理解 B"的顺序组织。
4. 正文控制在 1500-2500 字。
5. 不要包含习题或作业——那些已经由人工策划好了。
6. 如果涉及代码，用 Python 示例，注释用中文。

请直接输出课文正文（不要加前言、不要标注"课文正文"标题）。""",
    }
    for pid, content in prompts.items():
        register_prompt(pid, content, category="learning", variables=[])
    _REGISTERED = True


register_learning_prompts()
