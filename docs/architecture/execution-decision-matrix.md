---
doc_type: Architecture
doc_id: EXECUTION_DECISION_MATRIX_3915EF
last_reviewed: 2026-11-15
status: active
authority: supporting
---
# 执行决策矩阵

> **一句话**：帮你选「这件事该用程序、LLM、技能、Agent，还是流水线」——先按场景判断，细节与代码证据在文末附录。
> **状态**：Living Spec（与实现同步；冲突时以代码为准）· **v1.12** · 2026-10-17
> **互补文档**：[产物怎么验收](execution-quality-gates.md) · [入口厚/薄验收清单](execution-path-acceptance-checklist.md) · [能力剖面细节](capability-profile.md) · [知识 / Memory / CRAG](../guides/knowledge/knowledge-system.md) · [Agent 总览](../reference/agents/agent-system.md)（后端规则以本文为准）

---

## 1. 先记住五条

1. **能写死规则就别用模型**——权限、闸门、算术、已有 handler，都走程序。
2. **加能力从便宜到贵**——改现有代码 → Skill/CLI → Tool → 插件 → MCP → 新内核接口。
3. **行为靠配置字段，不靠「某个 Agent 名字」**——引擎里禁止按业务角色硬编码分支。
4. **想钉死怎么跑，写「执行混合」或显式后端**——二者都不会被能力剖面降级。
5. **工厂生成物尽量薄，但可声明期望跑法**——选 Agent 类型 + 技能/工具；推荐写 `architecture_profile`（E1）；团队 YAML 仍可覆盖。

---

## 2. 我该选谁？（按需求）

| 你想做的事 | 首选 | 别这样做 |
|------------|------|----------|
| 「满足条件就拒绝 / 必须可审计」 | **程序规则 / PolicyGate** | 让模型当权限系统 |
| 原子能力：读文件、调 API、算数（无业务 SOP） | **Tool**（可配 `meta_tool` 强制 code） | 纯提示词假装已执行 |
| 固定业务步骤 + 确定性副作用 | **handler Skill**（`handler.py`） | 用 prompt 假装写盘/调 API 成功 |
| 固定业务步骤，中间要模型填语义 | **prompt / hybrid Skill** | 把长 SOP 塞进流水线 `config.prompt` |
| 多步探索、自己选工具、做错能改 | **Agent 环**（`react_tools` 等） | 单次调用假装完成多步 |
| 固定多角色流水线 | **Workflow 编排**多 stage（stage 内仍是 Agent 或 Skill） | Agent 无门控互调；把 Workflow 当成「不要 Agent」 |
| 外部多工具 / 第三方维护的工具集 | **MCP**（见下方准入） | 为核心高频路径新建内核 Syscall |
| 写代码并落到磁盘 | 编码闭环；优先 Agent 环 | 空回复直接落盘 |

### 2.1 LLM vs 程序（硬规则）

| 条件 | 路径 |
|------|------|
| 结果必须可复现、可审计、可规则化 | **程序**（PolicyGate / handler / Tool） |
| 需理解自然语言、开放生成、语义填充 | **模型**（prompt / oneshot） |
| **单次**「模型出计划 → 程序执行」 | **`hybrid` Skill**（syscall `Skill.execute`） |
| **多轮**工具调用、观察结果、自我纠正 | **`agent` 循环**（`architecture_profile=react_tools` 等） |
| 算术 / 日期 / 结构化解析 / 转义规范化 | **禁止纯 LLM 心算** → Tool 或 `meta_tool` 强制走 code（见 §2.3） |

> 「两者都要」**不是**随便选 hybrid 或 Agent：单次计划+执行用 hybrid；需要多轮反馈用 Agent。

### 2.2 Tool vs handler Skill vs 程序

| 形态 | 何时选 |
|------|--------|
| **程序 / PolicyGate** | 权限、闸门、配额、合规——全局横切，不进业务 SOP |
| **Tool** | 原子、无业务步骤、多 Agent 可复用（`sys_tool_call`） |
| **handler Skill** | 有业务步骤/SOP、可复用、副作用可声明（`effects`），且执行是确定性代码 |
| **prompt Skill** | 步骤在 SOP 里，但中间判断必须靠模型 |

> **一句话**：横切策略用**程序**（PolicyGate / 闸门）；业务原子能力用 **Tool**；带业务 SOP 的确定性步骤用 **handler Skill**。

### 2.3 meta-tool（该算就算）

算术、日期差、JSON/CSV 解析、路径规范化等**确定性变换**不得交给模型「心算」。Stage/Agent 可声明：

- `meta_tool.enabled` / `auto_bind` — 优先绑定 code 类元工具
- `meta_tool.force` — 强制走 code（逃逸舱口）

**意图如何识别（不是模型自判）**：

1. **显式配置**：`meta_tool.force=true` / `enabled` → 直接偏好 code（不依赖文本匹配）。
2. **任务文本正则**：`meta_tool.detect_meta_tool_intent(task)` 用 `_INTENT_PATTERNS`（arithmetic / datetime / parse_transform / escape_hatch）匹配用户/stage 任务串。
3. **提示注入**：命中后在 tools 描述末追加 `[META TOOL]` hint，并把 `code` 置顶（`build_meta_tool_hint` / `ensure_code_meta_tool`）。

落点：`PipelineStageConfig.meta_tool` → `apply_meta_tool_config` → loop 上下文 `_prefer_code_meta_tool` / `_force_code_meta_tool`。

### 2.4 Workflow 与 Agent（不是二选一）

**Workflow / Pipeline = 编排壳**：决定 stage 顺序、handoff、HITL。
**每个 stage 内部**仍按 §3/§4 选 `execution_backend` + Skill：可以是 Agent 环，也可以是 handler / oneshot。
禁止把「用了 Pipeline」理解成「不许用 Agent」。

### 2.5 MCP 准入（硬标准）

| 选 MCP | 选薄 Tool |
|--------|-----------|
| 多工具包、外部维护、协议边界清晰 | 单原子操作 |
| **非**核心热路径（描述 token 贵） | 内部核心高频（宜进 ToolRegistry） |
| 已证明阶梯 1–4 做不到（见根 CLAUDE.md §20） | 扩展已有代码 / CLI / Skill 即可 |

新 MCP / 新 Syscall 合入须过 `scripts/check_cost_ladder.py`（E4）。

**最小「阶梯证明」模板**（PR / `# ladder-ok` / CAPABILITIES 任选其一写清）：

```text
why_not_1_extend: <为何不能扩已有代码/Skill>
why_not_2_cli:    <为何 CLI+SOP 不够>
why_not_3_tool:   <为何不能做薄 Tool>
why_not_4_plugin: <为何不能放 ~/.aiplat/plugins>
rung:             MCP | Syscall
blast_radius:     <失败/token/权限影响>
```

**证明质量最低标准（v1.9）**：

- `why_not_1_extend`、`why_not_2_cli`、`why_not_3_tool`、`why_not_4_plugin` 四项均非空，且每项不少于 20 字；
- `rung` 必须为 `MCP` 或 `Syscall`；
- `blast_radius` 必须说明失败/token/权限影响；
- 缺任一字段或明显占位符（如 `N/A`、`待补`）→ CI 硬失败。

内联 `# ladder-ok: <reason>` 理由需不少于 15 字；支持 `# ladder-ok: temporary until <date>`，到期后重新校验。仅写 CAPABILITIES 名字、无证明块且无合格 `# ladder-ok` → **不通过**。

### 2.6 执行封存（完成语义 · 平台规范）

「完成」不是模型说 DONE。封存是平台横切：DONE 前校验、DONE 后回执与质量复核。
**权威在 aiPlat Core**：公共入口 `execution_seal`（`check_done_verify` / `coding_deliverable_veto` / `seal_answer_with_receipts` / `seal_before_finish`）+ `quality_review_blocks_success`。叶实现 `bind_completion_to_receipts` 仅由 seal 调用；完成路径禁止直调。CoreFacade 有同名 re-export。
**Pi 壳不执行封存门禁**（见 [`HYBRID_ENTERPRISE.md`](../../packages/aiplat-pi-runtime/docs/HYBRID_ENTERPRISE.md) 非目标）。混合企业 ≠ 编码闭环已在 Pi 上跑完。

| 路径 | DONE 前 | 完成回执 | 质量复核可翻失败 | 现状 |
|------|---------|----------|------------------|------|
| **ReAct**（StageRunner 默认、`coding_closed_loop`） | `done_verify` + coding 交付否决 + `require_review` 跟进技能 | `seal_answer_with_receipts`（→ leaf `bind_completion_to_receipts`） | 有（finalize / orphan 编码路径） | **全套** |
| **PlanExecute** | 与 ReAct 相同的 coding 交付否决 + `run_done_verify`（异常对编码 fail-closed） | 步骤记 `_tool_receipts` + 完成前 `seal_before_finish` | finalize 会跑 | **封存对齐** — 不自动派发 autoreview，缺跟进则 ERROR，不标完成 |
| **Pipeline llm oneshot** | `gate_llm_file_output_stage`（落盘前，内走 `seal_answer_with_receipts`） | 无成功工具回执的「已修好 / 路径」**否决落盘**（不改写 `## FILE:` 正文） | stage QR 硬失败可置 FAILED | file + 硬 `require_review` **schema 强制**升 `react_tools`（`KEEP_LLM` 无效）；软审查仍可 oneshot + gate 否决 |
| **Workspace Execute** | 与 ReAct 相同（`inject_workspace_coding_defaults`） | 同 ReAct | 同 ReAct | `loop_type=plan_execute` 会建 PlanExecute；**file-output / `require_review` 仍强制 ReAct**（自动跟进审查只在 ReAct） |
| **Pi hybrid** | **无** | 仅 Memory 回写打 `[未核验]`/`[失败]` 与 `completion_*` 标签；**不改用户可见完成** | **无** | 桥只投递；PolicyGate / 编码宪法 / `task_model_lock` 仍在 Core `sys_llm_generate` |

规则（配置驱动，禁止按 `agent_id` 分支）：

1. `uses_file_output` / `refactor_sop` / `require_review` 的完成标准走 `PipelineStageConfig.done_verify`（及 `AIPLAT_CODING_STAGE_*`）。
2. 「已修好 / 文件路径」没有成功工具回执 → 前缀 `[未核验]` 或 `[失败]`。多个修复候选只封存得分最高的一个（`select_repair_candidate`）；`code` / `code_execution` / `shell`/`bash`（pytest / python 补丁 / 重定向写入）/ `test_executor` / `canary_runner` / `e2e_test` / `acceptance_checker` 对这组候选只放行一次成功验证（`block_extra_repair_verify`；失败可对同一方案重试）。候选块写入后换轮仍有效（`remember_repair_candidates`）。候选块出现前的 `code` 回执不证明最高分方案已通过。同一次 `code` 若仍包含被跳过方案的正文，则不执行。选型后 `file_operations` / `write` / `edit` 写入被跳过方案正文会被拒绝（ReAct facade 与 compiled react 同门）。选型前新建且正文就是被跳过方案的文件会删掉；覆盖已有文件时按检查点或写入前快照恢复。`code` 脚本中的字面量写入，以及执行后工作区内新建/改动的文件（变量路径；cwd / workdir / `_deploy_files_dir` / `output_dir` / 进程 cwd），也会记入回滚名单。差分写入挂上当次脚本；选型后按正文或脚本归属回滚（含该脚本新建的二进制，以及不超过 8KB 的被覆盖二进制，按基线 `prior_b64` 恢复；更大文件走检查点）。候选块出现前，第二段明显不同的补丁脚本（含短脚本、`python -c`）先不跑；`pytest` / `python -m pytest` / `ruff` 与同一脚本的小改动仍可跑。预测与实测不符（`_prediction_receipt.actual_pass=false`）不能声明已修好。这不是世界模型。契约向量：Python [`test_completion_receipt.py`](../../aiPlat-core/core/tests/unit/test_harness/test_completion_receipt.py) + 实现 [`completion_receipt.py`](../../aiPlat-core/core/harness/execution/completion_receipt.py)（与 Pi JS 同语义）。Pi 不记预测回执。
3. 对话型 orphan 可跳过质量复核（状态预算）；编码 / `skill_delivery=once` / `## FILE:` **不可**。orphan 状态探针读 DB 真实 status；无行或 `force_failed`/`quality_block` 与 completed 冲突时不得发明 completed。第二次 `finalize` 不得把已封 timeout/failed 再标 completed。`run_end` 载荷没有 status 时探针保持 running，不当完成。Agent / run_graph / run_events 探针均经 `_apply_sealed_failure_status`，元数据失败封存优先于 completed。`run_end` 探针若行状态是 completed 但元数据已封失败，仍返回 timeout/failed。
4. 校验环异常、QR 异常、StageRunner 编码默认预注入异常、ReAct eager finalize / PlanExecute finalize 异常、`_force_failed_status`（timeout/LLM 耗尽）、autoreview 不可加载：编码/审阅路径 **fail-closed**；StageRunner 失败优先于 skill 正文；CoreFacade 外层收尾不得把已封 timeout/failed 再改回 completed。
5. `skip_claude_md` 仅澄清 / prompt-Skill；材料问答与数字人顾问走 **slim**（`coding_policy_profile=off`），禁止整段 skip。
6. Workspace/`StageRunner` 尊重 `loop_type` / `architecture_profile=plan_execute`；**file-output 或 `require_review` 强制 ReAct**（PlanExecute 不自动派发 autoreview）。

---

## 3. 「架构」三层（别混称）

### 层 A — 这一步怎么跑？（执行混合）

| 名字 | 人话 | 适合 |
|------|------|------|
| **oneshot** | 问一次模型，出结果，不拿工具 | 单次写文档、出结构 |
| **react_tools** | 边想边用工具/技能，可多轮 | 查资料、改文件、多步任务 |
| **plan_execute** | 先列计划再执行 | 步骤多、要可控分解 |
| **reflect_loop** | 做完再反思一轮 | 质量敏感、愿意多花一轮 |

### 层 B — Agent 是哪一类？

标准类型 **6** 种。工厂生成时通常只选三者：**对话 / react / rag**。

### 层 C — 能力给多少？

见 [capability-profile.md](capability-profile.md)。可注入能力标志；**不得**压过显式钉死（见下）。

### 谁说了算？（优先级 · 已统一）

```
显式「执行混合」architecture_profile
  > 显式 execution_backend（schema 默认是 llm，写成 agent 即钉死）
  > 能力剖面的其它注入（工具/安全标志等）
  > schema 默认：单次模型
```

**规则（代码已对齐）**：`architecture_profile` **或** `execution_backend=agent` 均不可被 capability 降成单次模型。只有未来「推断出来的 agent 后端」才允许降级；当前 Stage 上的 `agent` 一律视为钉死。

**未来推断降级（预留）**：一旦实现「推断出的 agent」，降级时路径卡**必须**写清：

- `inferred_from` — 推断依据（如 `capability_profile` / 校准信号）
- `downgrade_reason` — 为何从 agent→llm
- `demote_skipped` — 若因显式钉死跳过，记 `architecture_profile` / `explicit_execution_backend`

编排级（辩论 / MoA / 多角色团队）是整条流水线组织方式，不是单个 Agent 的执行混合。

---

## 4. Skill 类型 + Stage×Skill 完整组合矩阵

### Skill 怎么执行

| 类型 | 人话 |
|------|------|
| **handler** | 跑同目录真实代码；没有文件就失败 |
| **hybrid** | **Syscall `Skill.execute`**：模型出计划再跑 handler。**Pipeline Stage**：与 handler 同支，直接跑 `handler.py`（不先 `sys_llm_generate`） |
| **prompt** | 模型按 SOP 推理 |

字段空：有 `handler.py` 倾向 handler，否则 prompt。
**未知/拼写**：**默认硬失败**（fail closed）。开发软降级须显式 `AIPLAT_EXECUTION_TYPE_SOFT_DEV=1` 或 `FAIL_CLOSED=0`。紧急放行见 §7 E5。

### 组合矩阵（有 `skill_name` 时）

| Stage `execution_backend` | Skill `execution_type` | `handler.py` | **实际路径** |
|---------------------------|------------------------|:------------:|--------------|
| 任意（含 `llm`） | `handler` | 有 | **直接 `handler.py`**，不进 llm/agent 分支 |
| 任意 | `handler` | 无 | **失败**（不降级 LLM） |
| 任意（含 `llm`） | `hybrid` | 有 | **Stage：直接 `handler.py`**（`path=hybrid`，`hybrid_semantics=stage_direct_handler`）；完整「LLM plan→handler」仅在 `sys_skill_call` → `Skill.execute`（`hybrid_semantics=syscall_plan_then_handler`） |
| 任意 | `hybrid` | 无 | **失败** |
| `llm` | `prompt` / 空→prompt | — | **`sys_llm_generate` + SOP**（不经 `Skill.execute` 主循环） |
| `agent` | `prompt` / 空→prompt | — | **StageRunner → ReAct/Plan 环**（见下「prompt 在 agent 环」） |
| 任意 | **未知** | — | **默认硬失败**；仅 SOFT_DEV / 授权 FAIL_OPEN 才 soft→prompt |

要点：

1. **handler / hybrid 永远先于 backend**——写了 `execution_backend=llm` 也不能绕过代码 Skill。
2. **Stage hybrid ≠ Syscall hybrid**（务必分清）：Stage 上的 `hybrid` **行为等同直接跑 handler**（无 LLM 规划）；要「模型出计划再跑 handler」必须走 **syscall** `sys_skill_call` → `Skill.execute`，或改用 `agent` 环内再 skill_call。路径卡用 `hybrid_semantics` 区分。
3. `prompt` + `llm`：**不**进 `Skill.execute` 的 handler 分支，是引擎 oneshot 读 SOP。
4. **`prompt` Skill 在 `agent` 环内**：Stage 绑定的 `skill_name`（prompt）**主要作为 SOP 注入** StageRunner / ReAct 的 system 侧（`_run_stage_skill` 读 SKILL.md body）；**不是**一上来当 Tool 调。环内若再 `sys_skill_call(其它 skill)`，才走 Skill 的 `effects` / PolicyGate / 依赖校验。
5. **Stage 绑定 prompt 的 `effects`**：进入 LLM 前会跑 `skill_side_effect_gate`——若 SKILL 声明写盘/网络/exec 等副作用却无 handler，**硬失败**（禁止「LLM 假装已执行」）。这是**拒演**闸门，**不是** PolicyGate 放行后的真实副作用执行；真实副作用仍只在 `sys_skill_call` / `sys_tool_call`（及 handler）路径生效。Stage 级 `effects` **不替代**环内 skill_call 的副作用门禁。

跑完记**路径卡**（不只 `path`）：

```text
decision = {
  architecture_profile, execution_backend, agent_type, capability_profile,
  execution_type, path / actual_path,   # handler | hybrid | agent | llm
  hybrid_semantics,                    # stage_direct_handler | syscall_plan_then_handler | ""
  upgrade_policy, inferred_from,
  downgrade_reason, demote_skipped,     # 为何降级 / 为何跳过降级
  stage_id, skill_name, handler_present, fail_closed_reason
}
```

`path` 与 `actual_path`：**当前恒等**（`build_execution_decision` 写入同一规范化值）。保留双字段是为将来「请求路径 vs 规范化/降级后路径」分列预留；今日审计读任一即可。

落点：`state["_execution_decision"]`、进度条、`decision_trace.execution`。

---

## 5. 工厂与工作区

- 工厂：选 对话 / react / rag + 技能工具；Skill **默认 prompt**。
- **E1**：推荐在 AGENT.md 写 `architecture_profile`（conversational→oneshot，react→react_tools，rag→react_tools）。conformance 校验：**生成物 AGENT.md 上**声明的值∈已知集且与 `agent_type` 兼容。
- **团队 YAML 覆盖**：YAML 同名字段优先于 AGENT.md（`team_planner` 空才回填）。conformance **不**对「YAML 最终跑法 vs AGENT 期望」做二次意图一致性校验——YAML 是部署钉死，视为运维覆盖；评审时以路径卡 `architecture_profile` / `inferred_from` 为准。
- **YAML 漂移 lint（v1.9 可选启用）**：`scripts/lint_team_yaml_profile_drift.py`，读取团队 YAML 与 AGENT.md；若 YAML 的 `architecture_profile` / `execution_backend` 与 AGENT.md 期望冲突，输出 WARNING；若冲突且 YAML 未附 `# drift-ok: <reason>`，可加 `--strict` 硬失败。默认 WARNING，不改变“YAML 优先”的部署语义。
- **E2**：仅当 PRD 要求确定性、无 LLM 副作用时，可声明 `execution_type: handler` 并同目录输出 `handler.py`（顶层 `execute`）；媒体目录名禁止自造 handler。注册时复制 sibling。
- 工作区 Execute：写文件类技能会注入编码闭环；`coding_closed_loop: false` 可关。
- 编码落盘：Pipeline llm 路径有落盘前校验；优先 Agent 环做 peer-review。

| 评审问题 | 建议 |
|----------|------|
| 只要问答？ | 对话型 + `oneshot` |
| 要工具 / 多步？ | react + `react_tools` |
| 主路径检索？ | rag + `react_tools` |
| 要审完再完成？ | 不要赌 oneshot；用工具循环 |
| 要确定性副作用？ | E2：`handler` + `handler.py`（非媒体目录名） |

---

## 6. 设计模式 → aiPlat 字段（官方映射）

| 模式 | 映射 | 状态 |
|------|------|:----:|
| Single Agent / 对话 | `agent_type=conversational` · oneshot 或轻环 | **原生** |
| Tool Use | `react_tools` + `required_tools` | **原生** |
| ReAct | `architecture_profile=react_tools` | **原生** |
| Plan-and-Execute | `architecture_profile=plan_execute` | **原生** |
| Reflection | `architecture_profile=reflect_loop` | **原生** |
| Self-Refine | `reflect_loop` + `done_verify` / 审查 skill | **组合** |
| Multi-Agent | 团队多 stage + handoff；或 `multi_agent` | **原生** |
| Router | `routing_mode`（llm 路由须 env opt-in） | **原生** |
| Debate | `debate_participants` | **原生** |
| MoA | `routing_mode=moa` / `moa_preset` | **原生** |
| Memory | MemoryManager / Team Brain / CRAG（横切，非 Stage 字段） | **组合** → [knowledge-system.md](../guides/knowledge/knowledge-system.md)（Memory 四层 / CRAG 回退） |
| Loop Engineering | `done_verify` + `upgrade_policy` + 编码闭环 | **组合** |
| Tree-of-Thoughts (ToT) | 无一等字段；**近似**：多 stage 并行候选 + `routing_mode=debate` 或 MoA 聚合 | **需扩展**（组合可用） |
| Graph-of-Thoughts (GoT) | 无一等字段；**近似**：多 Agent + handoff schema 门 + 汇聚 stage 合并子图结果 | **需扩展**（组合可用） |

**ToT 组合示例**：stage A/B/C 各自 `oneshot`/`react_tools` 出候选 → debate/MoA stage 选优 → 下游执行。
**GoT 组合示例**：多 worker Agent 产出带 `depends_on` / schema 边的中间件 → aggregator stage 按边合并 → 单一交付物。

### 6.1 与全局闭环的接口（v1.9）

- **Eval Pipeline**：消费路径卡 `decision` 字段，做离线回归、影子流量、金丝雀对比；关注 `actual_path`、`hybrid_semantics`、`downgrade_reason`、`stage_id`、`skill_name`。具体见 Governance 与 `apps/eval`。
- **Memory / CRAG**：消费 `execution_type`、`meta_tool`、`capability_profile`，决定检索深度与回退策略；具体见 [knowledge-system.md](../guides/knowledge/knowledge-system.md)。
- 本文不替代 Eval / Memory 细则，但定义**交互字段契约**：路径卡字段即接口，变更需同 PR 更新本文与其他文档。

Eval / 金标 / 值班板：见 Governance 与 `apps/eval`（`runs_eval` / gold）（本文不替代）；知识 / Memory / CRAG 闭环见 [knowledge-system.md](../guides/knowledge/knowledge-system.md)。

---

## 7. 默认安全与运维开关

| 行为 | 默认 | 说明 |
|------|------|------|
| 未知 `execution_type` | **硬失败（fail closed）** | 开发软降级：`AIPLAT_EXECUTION_TYPE_SOFT_DEV=1` 或 `FAIL_CLOSED=0` |
| `AIPLAT_EXECUTION_TYPE_FAIL_OPEN` | 关 | 须同时设 `REASON` + `BY` + `UNTIL`（未来时戳）才授权；缺任一或过期 → 仍 fail closed。启动写 sidecar + audit_log |
| capability 降级 agent→llm | **不对显式 agent / 执行混合生效** | 见 §3 |

**FAIL_OPEN 治理增强（v1.9）**：

- 开启期间启动写 sidecar + audit_log；
- 健康检查输出 WARNING（`execution_type_fail_open`）；
- 过期前 24h 输出提醒（`expires_within_24h`）；
- 过期后自动失效并记录；
- 不改变授权逻辑，只增加可观测性。

---

## 8. 还没做完的（勿当现状）

| 编号 | 状态 | 说明 |
|------|:----:|------|
| E1 | **已做** | 工厂可写 `architecture_profile`；conformance 校验意图；team_planner 从 AGENT.md 回填（YAML 优先） |
| E2 | **已做** | 工厂可选 `execution_type: handler` + 同目录 `handler.py`（须顶层 `execute`）；conformance `check_handler_pairing`；注册时复制 sibling；媒体目录名禁止自造 handler |
| E4 | **已做** | `lint_engine_skills.py`（handler/未知类型/prompt 写文件）+ `check_cost_ladder.py`（新 Syscall/MCP 须 CAPABILITIES 或 `# ladder-ok`）；pre-commit + architecture_guard |
| E5 | **已做** | FAIL_OPEN 须 reason/by/until；过期自动无效；sidecar + 启动 audit_log |
| O1 | **已做** | MCP 阶梯证明质量：v1.9 起 `check_cost_ladder.py` 校验模板字段完整性与最小长度；缺字段或占位符 → CI 硬失败 |
| O2 | **已做（可选启用）** | 团队 YAML vs AGENT.md 漂移 lint：`scripts/lint_team_yaml_profile_drift.py`；architecture_guard / pre-commit 默认 WARNING（exit 0）；`AIPLAT_YAML_DRIFT_STRICT=1` 或 `--strict` 硬失败 |
| O3 | **接口已定义** | Eval / Memory 全局闭环交互字段契约见 §6.1；细则以 `knowledge-system.md` / Governance / `apps/eval` 为准，须同步维护 |

---

## 9. 实施清单

1. 能规则化 / 权限闸门？→ 程序 / PolicyGate。
2. 原子无 SOP？→ Tool；要算数/解析 → meta-tool / code。
3. 单次语义、无工具？→ prompt / oneshot。
4. 单次「计划→程序」？→ hybrid Skill；多轮纠正？→ Agent 环。
5. 多角色？→ Pipeline **编排** stage（stage 内仍是 Agent/Skill）。
6. 外部多工具？→ MCP（先证明 Tool/Skill 不够）；合入过 cost ladder。
7. 编码落盘？→ 闭环 + §2.6 封存；ReAct 与 PlanExecute 完成前都走交付否决与回执绑定；llm oneshot 不能代替审阅。
8. 生成物？→ 三类型 + 推荐 `architecture_profile` + 默认 prompt；确定性副作用才用 E2 handler。

---

## 附录 A · 字段与环境变量

| 键 | 作用 |
|----|------|
| `architecture_profile` | 钉死执行混合（最强）；工厂 AGENT.md 可选（E1） |
| `execution_backend` | `llm` \| `agent`（写成 agent = 显式钉死） |
| `upgrade_policy` | `off` \| `signals` \| `aggressive` |
| `capability_profile` | `auto` 或显式等级 |
| `agent_type` / `execution_type` | 类工厂 / Skill 执行形态 |
| `meta_tool` / `done_verify` / `review_gate` / `uses_file_output` | 偏码与编码闭环 |
| `pipeline_mode` / `routing_mode` / 辩论·MoA | 编排 |
| `AIPLAT_EXECUTION_TYPE_FAIL_CLOSED` | `1` 强制硬失败；`0` 显式 soft（同 SOFT_DEV） |
| `AIPLAT_EXECUTION_TYPE_SOFT_DEV` | `1` 开发 soft→prompt（默认关） |
| `AIPLAT_EXECUTION_TYPE_FAIL_OPEN` + `_REASON` / `_BY` / `_UNTIL` | E5 紧急放行（三者齐全且未过期）；v1.9 增加告警与过期提醒 |
| `AIPLAT_META_TOOL_*` / `AIPLAT_DONE_VERIFY*` / `AIPLAT_CODING_STAGE_*` | 元工具 / DONE / 编码默认 |
| `AIPLAT_DYNAMIC_ROUTER_ENABLED` | 模型动态路由 opt-in |
| `AIPLAT_EXECUTION_AUDIT` | Skill actual_mode 审计 |

---

## 附录 B · 代码证据

| 主题 | 符号 |
|------|------|
| 执行混合 | `schemas_builder.ARCHITECTURE_PROFILES` |
| Stage×Skill | `pipeline_engine._run_stage_skill` |
| Skill 执行 | `apps/skills/registry.Skill.execute` |
| 类型规范化 | `execution_type_policy.coerce_execution_type` |
| 默认 fail closed / E5 | `execution_type_fail_closed` · `fail_open_governance_status` · `record_fail_open_audit_async` |
| E4 CI | `scripts/lint_engine_skills.py` · `scripts/check_cost_ladder.py` |
| E2 handler Skill | `generated_conformance.check_handler_pairing` · `builder_project_service` 复制 handler.py · `agent_engineering` SOP |
| E1 工厂意图 | `generated_conformance._check_architecture_profile_intent` · `team_planner` 回填 · `agent_engineering` SOP |
| meta-tool | `PipelineStageConfig.meta_tool` · `meta_tool.apply_meta_tool_config` · `_prefer_code_meta_tool` / `_force_code_meta_tool` |
| 降级门闩 | `pipeline_stage._apply_capability_profile`（跳过显式 agent/profile） |
| 路径卡 | `build_execution_decision`（含 `hybrid_semantics`、`stage_id`、`skill_name`、`handler_present`、`fail_closed_reason`）· `_emit_execution_decision` |
| meta-tool 意图 | `meta_tool.detect_meta_tool_intent` · `_INTENT_PATTERNS` |
| 工厂 SOP | `agent_engineering/SKILL.md` |
| 工作区闭环 | `inject_workspace_coding_defaults` |
| 执行封存 | §2.6 · `execution_seal`（`coding_deliverable_veto` / `check_done_verify` / `seal_answer_with_receipts`）· `quality_review_blocks_success` · `finalize_agent_after_skill_delivery` · Pi `bindCompletionToReceipts`（仅 Memory） |
| 回执契约向量 | `aiPlat-core/core/tests/unit/test_harness/test_completion_receipt.py` + `completion_receipt.py`（原 `fixtures/completion_receipt_vectors.json` 未落地，以测试为准） |
| Memory 寿命 / 选模锁 | [system-architecture-contract.md](system-architecture-contract.md) Sticky 行 · sticky 仅 CoreFacade · `task_model_lock` 仅 Core（`AIPLAT_CAPABILITIES.md`） |
| 成本阶梯 | 根 `CLAUDE.md` §20 · `check_cost_ladder.py` |
| YAML 漂移 lint | `scripts/lint_team_yaml_profile_drift.py`（v1.9） |
| UI E2E 规范 | `engine/skills/e2e_test` handler（单页 recon 或 flow 多步）· `parse_flow`/`scaffold_flow_spec` · `validate_e2e_deliverable` + seal veto · `references/flow-rules.md` · **Pi 不重做** |
| Memory / CRAG | [knowledge-system.md](../guides/knowledge/knowledge-system.md) |

**维护**：改上表路径时同 PR 更新本文；破坏性语义升 minor。
**非目标**：不替代 PolicyGate 细则、合入物理闸门、CAPABILITIES 全表。

---

## 变更记录

| 版本 | 日期 | 说明 |
|------|------|------|
| v1.10 | 2026-10-17 | §2.6 执行封存矩阵；PlanExecute/`seal_before_finish`；ReAct+llm 经 `seal_answer_with_receipts`；回执以 `test_completion_receipt` 为准；Memory/选模见 system-architecture-contract + CAPABILITIES |
| v1.12 | 2026-10-17 | §2.6：多个修复候选时 `code`/`code_execution` 只放行一次；候选块换轮仍有效（`remember_repair_candidates`） |
| v1.11 | 2026-10-17 | 附录 B：UI E2E 规范唯一源 `e2e_test` + `browser.list_elements`；Pi 不重做 |
| v1.9 | 2026-10-12 | 治理增强：O1 MCP 证明质量校验；O2 YAML 漂移 lint（可选启用）；O3 Eval/Memory 接口定义（§6.1）；路径卡扩展 `stage_id`/`skill_name`/`handler_present`/`fail_closed_reason`；FAIL_OPEN 告警与过期提醒；成本阶梯内联 `# ladder-ok` 与质量最低标准 |
| v1.8.1 | 2026-10-12 | 可选澄清：Stage prompt `effects`=拒演闸门非整跑 PolicyGate；`path`≡`actual_path`（预留分列）；§8 登记 O1–O3 |
| v1.8 | 2026-10-12 | 细节澄清：Stage vs Syscall hybrid（`hybrid_semantics`）；prompt 在 agent 环用法；meta-tool 意图检测；程序 vs Tool 一句话；MCP 证明模板；ToT/GoT 组合示例；YAML 覆盖与 conformance 边界；推断降级字段预留 |
| v1.7 | 2026-10-12 | 正文补齐：LLM/程序硬规则、hybrid vs Agent、Tool/handler/程序边界、meta-tool、Workflow 编排语义、MCP 准入（回应 v1.3 选型评审） |
| v1.6 | 2026-10-12 | E2 handler Skill 闭环标已做；E4 成本阶梯 `check_cost_ladder` 接入 pre-commit / architecture_guard |
| v1.5 | 2026-10-12 | 默认 fail closed；E1 工厂 architecture_profile + conformance；E4/E5 标已做；SOFT_DEV / FAIL_OPEN 治理 env |
| v1.4 | 2026-10-11 | 完整 Stage×Skill 矩阵；显式 backend 不可 demote；路径卡补齐字段 + hybrid；设计模式映射；安全默认与 Memory/Eval 指针 |
| v1.3 | 2026-10-11 | 可读性改版（场景优先，证据进附录） |
| v1.2 | 2026-10-11 | E3 路径卡 |
| v1.1 | 2026-10-11 | 优先级链 + 未知类型硬失败 |
| v1.0 | 2026-10-11 | 首版 |
