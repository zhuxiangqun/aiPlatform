---
doc_type: Report
doc_id: EVO_SYS_V10_BEHAVIOR_ASSET_LOOP_GAP
status: measurement
authority: evidence
purpose: 对照「行为资产闭环」启发式与 v1.0 标准/实现差距（文档先于程序）
created: 2026-12-04
last_reviewed: 2026-12-04
owner: 朱向群
note: OD11-OD13 closed; ADR 1.1 Accepted; P-prog-1/2 landed 2026-12-04
---

# 行为资产闭环差距（文档测量 · 非认证）

> **性质**：测量与 backlog 依据。**不是**标准修订正文，**不是** `certified` / E5 宣称。  
> **启发来源**：公开叙事文对「记忆检索 vs 验证闭环」的分层（含虚构情节；技术判断单独取用）。  
> **权威契约**：仍以 `docs/standards/evolution-system/v1.0/` ADR Accepted 为准；冲突须 ADR 修订。  
> **程序**：本文件**不授权改码**；程序另开任务（见实施计划 §12）。

## 1. 启发式四步（非规范术语）

| 步 | 含义（启发式） | 对内宜用术语 |
|---|---|---|
| scan | 从失败/轨迹抽取可复用模式 | 登记 / atom / gotcha |
| validate | 对照条件复验，排除幻觉 | 独立 case 验证 / holdout / 回归 |
| mutate | 泛化边界 | 规则草案扩写 |
| solidify | 固化为可复用资产 | promoted 草案 →（门禁后）表达 |

**禁止**：把启发式商品名（GEP/Capsule 等）直接写成标准 MUST 词汇，除非 1.1 ADR 吸收并定义。

## 2. 与 v1.0 标准的关系

| 标准已有（应保留） | 对行为资产的含义 |
|---|---|
| Genome 登记 → 沙箱搜索 → Fitness → Safety → **HUMAN_GATE** → Canary | 参数/策略类进化的主通道；生产表达不可跳过人批 |
| 跨宿主 v1.0 仅元数据/证据包 | 「群体遗传」愿景**正确延后**；非本差距文件的近端目标 |
| 算法是搜索器非立法者 | 自动写 skill/原子**不得**绕过门禁改生产行为 |

| 标准可能不足（候选修订，见 OD11–OD13） | 说明 |
|---|---|
| EV 测量面偏 Genome/实验，弱绑定「失败教训→验证→固化」 | `experience_feedback` 在 CAPABILITIES/治理侧已存在，但未进入附录 N 主映射表 |
| SECI POST_LOOP 高分对话→原子 | 偏「自动沉淀」；与「对照验证后固化」不在同一验收条 |
| 「升级只生成草案不改写 SKILL.md」 | 实现侧已有；宜确认是否升格为附录 MUST（防 Hermes 式未验证 skill 直接进生产） |

## 3. As-Is 路径对照（代码事实优先）

| 路径 | 触发 | 产物 | 固化前验证 | 生产表达 |
|---|---|---|---|---|
| `experience_feedback`（`register_failure` → `record_verification`×2 → promote） | 守卫/conformance/人工 | gotcha + 规则**草案** | **有**（双独立 case；confidence；高风险人确） | **不**自动改 SKILL.md |
| SECI POST_LOOP（scored>0.8→atom→关联→收敛） | 自动 | KnowledgeAtom / Link | **弱/间接**（分阈值值，非对照复跑） | 权重/路由侧；非 Capsule 门禁 |
| `evo_compute` Genome 夜跑/离线搜 | 调度/实验 | Candidate / 血缘 | holdout / Neg / HG | MUST HUMAN_GATE |
| `EvolutionEngine.nightly_evolution`（meta/skill_processing/SFT 触发等） | 夜间 | 多步运维型 | 视步骤 | 不得跳过 HG 宣称 |
| 知识抽取 pending→确认 | 人工审 | 本体草稿 | 人审 | 确认后入库 |

## 4. 差距表（相对「验证后固化」）

| # | 差距 | 严重度 | 文档动作 | 程序（另开任务） |
|---|---|---|---|---|
| G1 | 行为教训链路未进附录 N / EV 映射 | 中 | 本文件 + 实施计划 §12；OD11 | 映射表程序化前仅文档 |
| G2 | SECI 自动原子缺少「对照验证」门禁叙事 | 中 | OD12；白皮书 1.1 候选句 | 可选：高风险原子须 verification |
| G3 | promoted 草案 → 可执行 skill/路由 的**明示状态机**分散 | 高 | §12 backlog B1 | 统一「草案→HG→表达」台账 |
| G4 | validate 缺少「最小对照复跑」模板（渲染类可控实验） | 中 | §12 B2 证据模板 | 按域接 EvaluatePort 复跑 |
| G5 | 跨 Agent 共享「已验证行为资产」仅有 Team Brain best-effort | 低（v1.0 延后） | 记入 Operational 愿景 | 不进近端程序 |

## 5. 文档先于程序的顺序

```text
1) 本差距文件评审（作者）
2) OD11–OD13 裁定是否改标准 1.1
3) 实施计划 §12 backlog 勾选近端条目
4) 另开程序任务（原则 7–8）；禁止借本文改内核
```

## 6. 诚实边界

- 不因本文件宣称进化系统整体达标或「已具备 GEP」。  
- 不把虚构演示故事当作当前实现状态。  
- 标准条款若经 OD 确认有缺陷 → **走 ADR 修订**，不静默改 MUST。
