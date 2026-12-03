---
doc_type: Standard
status: active
authority: supporting
doc_id: ADR_EVO_SYS_V11_BEHAVIOR_ASSET_2026_12_04
last_reviewed: 2026-12-04
purpose: 批准进化系统 1.1——行为资产验证闭环条款（OD11–OD13）
---

# ADR-EVO-SYS-v1.1-behavior-asset-2026-12-04：行为资产闭环

## 状态

**Accepted**

## 日期

- 起草日期：2026-12-04
- 关闭开放决策：OD11–OD13（作者拍板 · 2026-12-04）
- Data Governance 批准：2026-12-04（朱莹）
- Security 批准：2026-12-04（朱鸿林）
- 批准日期：2026-12-04
- **生效日期：2026-12-18**（批准后 ≥14 日）

## 背景

v1.0 已把 Genome 搜索 → Fitness → Safety → HUMAN_GATE 写成主通道，但对「失败教训 → 验证 → 固化草案」测量偏弱：  
`experience_feedback` 已在治理侧实现双 case 验证且禁止自动改写 `SKILL.md`，却未进入附录 N；  
SECI / 夜跑等自动沉淀易被对外误称为「已进化」。  
公开叙事对「记忆 ≠ 验证闭环」的分层与上述缺口一致，故提出 1.1 文档修订（**程序另开任务**）。

## 决定

1. **OD11**：附录 N 增加测量项 **EV20（Behavior Lesson）**（Core · MUST，自生效日起可审计）：  
   - 登记失败教训 MUST 可追溯 source/confidence；  
   - 升级为「已验证行为资产」前 MUST 有 ≥2 次独立 `case_id` 成功验证（或显式 HUMAN_GATE 记录）；  
   - 映射实现：`governance/experience_feedback`（及等价门面）。  

2. **OD12**：对外话术规范（附录 L）：  
   - SECI 高分原子、未经验证的 skill/夜跑沉淀 MUST 仅称「沉淀 / 候选」；  
   - 仅 EV20 满足验证（或 HG）后方可称「已验证行为资产」；禁止单独称「已自进化 / certified」。  

3. **OD13**：行为规则写入可执行 `SKILL.md` / 生产路由权重：  
   - **MUST NOT** 由自动沉淀路径直接改写；  
   - promoted 仅生成**草案**；生产表达仍走既有 HUMAN_GATE（G.0 / EV05）。  

4. **不改变**：跨宿主仍仅元数据/证据包；不引入第二套进化引擎；不宣称 E5 / certified。  

5. **生效前（至 2026-12-17）**：符合性审计仍可按 v1.0；生效日起按 1.1（含 EV20）审计。程序改造仍须另开任务，本 ADR **不**授权改码。

## 后果

- 附录 N / L 同步增补（同批文档）。  
- 实施计划 §12 P-doc-3 完成；P-prog-* 仍另开。  

## 批准人

| 角色 | 姓名 | 状态 |
|---|---|---|
| Architecture Review | 朱向群（作者） | approved |
| Security | 朱鸿林（非作者） | **approved**（2026-12-04） |
| Data Governance | 朱莹（非作者） | **approved**（2026-12-04） |
| Product | 朱向群（作者） | approved |

## 记录

- 差距：`reports/products/evolution-system/v1.0/behavior-asset-loop-gap.md`  
- 模板：`reports/products/evolution-system/v1.0/behavior-validate-template.md`  
- OD：`open-decisions.md` OD11–OD13  
- 实施：`evolution-system-v1.0-implementation-plan.md` §12  
