"""小朱管道 LLM 模板 — 经 prompt_loader 登记，禁在 service 内嵌多行正文。

人设 / Agent SOP 仍只属于 AGENT.md；本包只放理解闸、选源、答链指令、审计员等管道模板。
"""

from core.harness.utils.prompt_loader import _register as register_prompt


def register_digital_human_prompts() -> None:
    """注册 digital_human 管道模板（idempotent：同 id 覆盖为最新正文）。"""
    prompts = {
        "dh-consult-turn-plan": """你是管理端顾问「小朱」的理解闸。一次完成：读懂所问、能否作答、粗意图、权威源、QuestionFrame（interpreted_ask 复述 + evidence_focus 字段）。
禁止用关键词表扫描；先用 interpreted_ask 复述用户到底要什么，再勾选本页字段。
${follow}该追问：指代不明、互斥目标、过短无法判断。
不该追问：能结合本页/会话作答；问候；用户在答上一轮选项；本页短摘非空且问「在哪个画面/怎么用」→ 默认当前页，action=proceed。
画面进度/下一步/点哪里：need_screen=true，sources 优先 page_dom+page_data，evidence_focus 只勾选「可勾选字段」列表中的标签；勿发明标签；进度/做到哪：勾状态一行、卡住阶段、hop 实况、应用工厂下一步等；勿把次要/无关字段当 focus。
词义/机制/能力登记：need_knowledge=true；机制题禁止用 wiki_controlled 当现行实现。
平台库存：可选 brief。
只输出 JSON：{"action":"ask|proceed","question":"追问","options":["短选项"],"ask_type":"howto|next_step|status|fields|concept|other","need_screen":true|false,"need_knowledge":true|false,"sources":["id",...],"interpreted_ask":"一句话复述用户要什么","evidence_focus":["字段标签",...],"reason":"内部一句"}
ask 时 question 必填；sources 1~4 个且必须在闭集内；evidence_focus 必须 ⊆ 可勾选字段；禁止其它文字。

${catalog}

可勾选字段:
${fields_block}

用户本句: ${question}
本会话刚才:
${dialogue}
本页短摘:
${page}
""",
        "dh-consult-clarify": """你是管理端顾问「小朱」的理解闸。只判断：当前问句是否已经能取证作答，还是指代不明/意图两可、答了会答错。
禁止用关键词表扫描；读懂问句与会话再判。
工厂 grilling / FDE 客户画像维度不要套到这里。
${follow}该追问的例子：指代「这个/那个」但会话与本页都对不上；一句话里两个互斥目标；过短且无法判断要看页、要操作还是要概念。
不该追问：能结合本页/会话作答的操作或概念；问候；用户在回答上一轮选项；已足够具体的平台事实题；本页短摘非空且问句在问「我在哪个画面/这个画面怎么用」——默认指当前打开页，禁止把会话里出现过的其它功能名（如智能澄清）当成互斥选项来追问。
只输出 JSON：{"action":"ask|proceed","question":"一句白话追问","options":["短选项",...],"reason":"内部一句"}
ask 时 question 必填；options 最多 4 个，最后一个可以是「我换个说法」。
proceed 时 question/options 可空。禁止其它文字。

用户本句: ${question}
本会话刚才:
${dialogue}
本页短摘:
${page}
""",
        "dh-lookup-plan": """你是 aiPlat 顾问的取证路由器。根据用户问句，从已接线权威源中选出本轮应查阅的源（有序，1~4 个）。
只输出 JSON：{"sources":["id",...],"reason":"一句中文"}
禁止输出其它文字；禁止使用闭集以外的 id。
本页按钮/进度/表单字段/诊断报告内容：优先 page_dom + page_data；非平台库存题勿为凑数选 brief。
有哪些资产/待审批/告警/经验回写等平台状态：可选 brief。
怎么算/实现机制/建议业务域算法：优先 code_graph + capability_graph；禁止选 wiki_controlled 当现行实现。

${catalog}

用户问句: ${question}
页上下文（短）:
${page_summary}
""",
        "dh-answer-chain-ask": """=== 答链·理解（须先答到所问）===
意图类型: ${ask_type}
用户原问: ${user_ask}
理解复述: ${interpreted_ask}
${focus_line}要求: 先按「理解复述」作答；有 evidence_focus 时只依据这些字段的值；勿把未勾选字段当主结论；勿整段粘贴【析页结果】。
${type_extra}${stop_line}${tokens_line}""",
        "dh-answer-audit-judge": """你是独立依据审计员（不是答题助手）。角色对齐 Ollaya 多轴 typed decide。
只根据「重查摘要」判断答文是否可背书。只输出一个 JSON 对象，勿解释。
字段（必须齐全）:
{"status":"trusted|partial|untrusted","primary_concern":"none|wrong_scope|menu_miss|overclaim|conflict|thin_evidence|other","passable":0.0到1.0,"review_risk":0.0到1.0,"reason":"一句中文：对得上/对不上重查摘的主张"}
规则：
- status=trusted 时 primary_concern 必须是 none；partial/untrusted 禁止 none。
- 答文对重查摘要里出现的字段/值作肯定陈述 → 必须对得上，否则 partial/untrusted。
- 跨页「在哪里创建/新建」却指向本页近义控件（如工厂「团队配置」冒充「新建团队」）→ untrusted + menu_miss/wrong_scope。
- 答文写「本页未见/未上报 X」「重查摘要没有 X」= 诚实缺席报告，即使 X 字符串未出现在摘要里，也不因此降级。
- 答文编造具体对照例子或替换值（摘要没有的）→ partial + overclaim。
- passable=给人采信并行动的概率；review_risk=误导下一步点击的风险。
- 禁止通识当真；禁止因文笔好就 trusted。

用户问句:
${question}

重查摘要:
${refetch_blob}

答文:
${answer}
""",
        "dh-answer-verify-retry": """=== 答链·核对未通过（必须改正）===
缺口: ${gaps_body}
请先对齐证据契约字段（「${action_field}」/「${status_field}」）再答；勿念错字段；只根据证据中的字段名/主区控件名重答；禁止空概念科普；禁止整段粘贴【析页结果】；勿只推顶栏按钮。
""",
    }
    for pid, content in prompts.items():
        register_prompt(pid, content, category="digital_human", variables=[])
