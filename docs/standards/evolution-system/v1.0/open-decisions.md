---
doc_type: Decision
doc_id: EVO_SYS_V10_OPEN_DECISIONS
status: active
purpose: 批准后仍开放的决策（不阻塞标准生效）
last_reviewed: 2026-12-04
---
# 开放决策（Open Decisions）

> 标准包已 ADR Accepted（生效 2026-12-12）。下列项可在 1.1 或程序里程碑裁定。  
> **2026-12-04**：增 OD11–OD13（行为资产闭环；见 `behavior-asset-loop-gap.md` + 实施计划 §12）。**未关闭前不得静默改 v1.0 MUST。**

| ID | 问题 | 选项 | 建议默认 | 状态 |
|---|---|---|---|---|
| OD1 | `domain_id` 升 MUST 的版本时机 | 本版 SHOULD / 1.1 MUST | 1.1 | 开放 |
| OD2 | 数字人 UI「健康切片」文案 | 文案-only / 改布局 | **文案已落** EvolutionStatus 页头+健康 Tab | **关闭** |
| OD3 | Experiment 存哪 | evo_compute 新表 / 复用提案台账 | **独立台账** `evolution_experiments.py`（提案仅作代理列表） | **关闭** |
| OD4 | 冻结窗谁有权开 | Domain Owner / Security / 平台值班 | **Security∨Owner**（`assert_freeze_operator`；旁路 `AIPLAT_EVO_FREEZE_SKIP_RACI`） | **关闭** |
| OD5 | 第二宿主试点选谁 | 内部 Stub / 真实子系统 | **v1.0 仅 StubHost**；真实宿主待 Owner 提名后重开 | **关闭（Stub）** |
| OD6 | 与旧 evo 实施计划合并 | 批准后立即 / Gate 后 | **已关**：旧文 supporting | 关闭 |
| OD7 | 标准生效日 | — | **2026-12-12** | **关闭** |
| OD8 | HUMAN_GATE 范围 | — | **全部生产表达**（G.0） | 关闭 |
| OD9 | APPROVED 缺省时效天数 | 7 / 14 / 30 | **30 天**（`approval_ttl_sec=30*86400`；UI 展示过期） | **关闭** |
| OD10 | catalog 迁入标准包 | 批准时 / 1.1 | 1.1 冻结+校验和（当前仍 reports/） | 开放 |
| OD11 | 「行为教训」是否纳入附录 N 测量（与 Genome 并列） | 仅治理侧文档 / 1.1 增 EV 行 | **1.1 增 EV20 映射**；程序另开 | **关闭（2026-12-04 拍板）** → [ADR 1.1 Accepted](./ADR-EVO-SYS-v1.1-behavior-asset-2026-12-04.md)（生效 2026-12-18） |
| OD12 | 未对照验证的自动沉淀（SECI 原子 / 夜跑 skill）对外话术 | 可称进化 / 仅称沉淀 | **仅称沉淀**；已验证须 verification 或 HG | **关闭（2026-12-04 拍板）** → 同上 ADR |
| OD13 | promoted 规则草案改写 `SKILL.md` | 禁止自动 / 低风险自动 / 一律 HG | **禁止自动改写**；生产表达走 HG | **关闭（2026-12-04 拍板）** → 同上 ADR |
