---
doc_type: DecisionLog
doc_id: EVO_SYS_V10_OPEN_DECISIONS
status: active
purpose: 批准后仍开放的决策（不阻塞标准生效）
last_reviewed: 2026-11-28
---

# 开放决策（Open Decisions）

> 标准包已 ADR Accepted（生效 2026-12-12）。下列项可在 1.1 或程序里程碑裁定。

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
