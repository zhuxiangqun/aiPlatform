# 小朱 — 受控自演进（子系统契约）

> **状态**：以 2026-12-11 代码为准。  
> **归属**：演进详设；顾问能力契约正文只留摘要（[`XIAOZHU.md` §2.7](./XIAOZHU.md)）。  
> **产品定义**：[`小朱产品定义.md`](../../../../docs/products/digital-human/小朱产品定义.md)　**运行迭代**：[`RUNTIME.md`](./RUNTIME.md)  
> **冲突**：以代码为准，24h 内同步本文。

目标：小朱像「可见的进化生命体」——能说清学了什么、待批什么；**不是**生产无门禁自主改核心。`e5_claimed` 恒 false。

---

## 1. 七域机读目标

实现：`evolution_goals.py`；简报「七域进化目标」；管理端 title/description/benefit + 真历史曲线。

| 可读名 | goal_id | 达标 |
| --- | --- | --- |
| 小朱答得怎么样 | `consultant.sft_quality.v1` | 好评率≥0.7 且样本够 + 结构 holdout（AND） |
| 该测的能力测全了没 | `eval.coverage.v1` | 覆盖率≥0.90 |
| 交付清单做到哪了 | `fde.evidence.v1` | 证据覆盖≥0.95 |
| 沉淀的经验靠谱吗 | `knowledge.case_fitness.v1` | mean(reward_ema)≥0.8 且待批不过堆积 |
| 试点试验准备好了没 | `evo.pilot_sandbox.v1` | 三试点均有可回放候选（≠生产最优） |
| 记忆压缩还顶不顶用 | `memory.compression_fitness.v1` | 压缩节省比≥0.30（样本不足 → 还缺数据） |
| 上下文注入层成功率 | `context.bus_layer_success.v1` | ContextBus 层 ok 占比≥0.85（无样本 → 还缺数据） |

提案 payload 挂 `goal_id` + `goal_progress` + `expected_benefit`。  
测量历史：`evolution_metrics.py` → `~/.aiplat/digital_human/goal_metrics.jsonl`（按 goal 约 5 分钟节流）；状态 API 回 `series`。  
ContextBus 诊断环：`record_context_bus_diagnostics` → ring + `context_bus_diagnostics.jsonl`。  
诚实锁：记忆/上下文批准只写回执建议，不改 MemoryManager 默认、不改 ContextBus 实现、不强制顾问热路径注入 Episodic。

---

## 2. Phase B 最小优化闭环

实现：`evolution_optimize.py`；结果只进 HUMAN_GATE/沙箱。

| 域 | 自动草稿 | 仍禁止 |
| --- | --- | --- |
| 顾问 | 低好评轨迹 → `seed_qa`（扫描/Facade） | 自动 `purpose_bind` 生效 |
| 评测 | `remediation_plan` 补测清单 | 改 runs_eval 策略 |
| FDE | `completion_plan` 步骤补齐序 | 自动改 plan status |
| 知识 | `target_state_summary` + enqueue | `auto_apply` 入图 |
| 试点 | 沙箱短程 DE → `best_genes` | `use_global_router` |
| 提示词 | 离线 `PromptOptimizer(platform_consultant)`（OS Envelope offline 面；dry_run 默认） | 热路径每轮优化；无人批改 AGENT.md |
| 记忆 | `memory_evolve` 建议回执 | 静默改压缩频率/默认策略 |
| 上下文 | `context_evolve` 建议回执 | 静默改 ContextBus / ControlProfile |

---

## 3. 多环与提案类型

| 环 | 自动？ | 入口 |
| --- | --- | --- |
| 快环·习性笔记 | 自动生效 | `remember_*` |
| 中环·策展 SFT Job | 达标可自动提 Job | `maybe_submit_digital_human_sft` |
| 慢环·升生产/巩固 | **须人批** | `create/decide_evolution_proposal`；WS `evolution_list` / `evolution_decide`；口令「批准第N条」；`/diagnostics/evolution-status` |
| 平台 evo 试点 | ✅ Phase2 | `propose_pilot_config` / `ensure_pilot_config_proposals`；批准 → `record_human_gate_decision` + **沙箱** `request_evo_canary_cutover(use_global_router=False)` |
| FDE/评测/知识/记忆/上下文 | ✅ 域桥+活源 | 扫描 inventory + 高奖励案例 + 压缩/注入健康；浮层「扫描领域进化」；知识尽力 enqueue；记忆/上下文仅回执 |

提案类型：`habit_promotion` | `seed_qa` | `sft_promote` | `purpose_bind` | `constitution_patch` | `pilot_config` | `knowledge_evolve` | `eval_coverage` | `fde_evolve` | `memory_evolve` | `context_evolve`。

状态词对齐 evo：`HUMAN_GATE` → `APPROVED|REJECTED` → `APPLIED` →（纠偏）`ROLLED_BACK`。

---

## 4. 诚实锁与选模

| 锁 | 行为 |
| --- | --- |
| `production_model_changed` | 恒 false |
| `sft_promote` | 批准前过 `evaluate_sft_promote_gate`（种子 holdout）；通过才 APPLIED，失败保持 APPROVED；通过后链式生成 `purpose_bind` 待批 |
| `purpose_bind` 批准 | 写 `purpose_bind.json`；**默认不改选模**；仅 `AIPLAT_DH_PURPOSE_BIND=1` 时顾问热路径可读绑定模型 |
| 紧急跳过评测门 | `AIPLAT_DH_SFT_PROMOTE_SKIP_GATE=1`（仍不改选模） |
| 试点 | **默认不** `use_global_router` |

口令：「准备试点提案」→ 三试点幂等待批；「申请绑定」→ `purpose_bind`；「扫描领域进化」→ 多域待批；「批准第N条」→ 有界应用。

---

## 5. 管理端可见面 + 方向纠偏

实现：`evolution_status.py` + `/diagnostics/evolution-status`。

| 阶段 | 动作 | 效果 |
| --- | --- | --- |
| 待批 `HUMAN_GATE` | **拒绝** | → `REJECTED`；不落地 |
| 已 `APPLIED` / `APPROVED` | **回滚**（填原因） | → `ROLLED_BACK`；有界撤销 |
| 习性笔记偏了 | `remember_correction` / 新 `seed_qa` | 追加纠正，不删历史 |

聚合 API：`get_evolution_status_snapshot` / `GET /api/core/digital-human/evolution/status`。  
决定/回滚：`POST .../proposals/{id}/decide`、`POST .../proposals/{id}/rollback`。

**非目标**：不宣称可逆远端 SFT Job 权重；不自动改 `best_model_for_purpose`；不回填假曲线；不把本页当作 FDE evolution Tab 唯一入口。

---

## 6. 证据锚点（pytest）

路径均在 `aiPlat-core/core/tests/unit/test_harness/test_digital_human/`（历史目录名）：

| 主题 | 测试文件 |
| --- | --- |
| 提案 / 人批 | `test_evolution_proposals.py` |
| 状态快照 | `test_evolution_status.py` |
| SFT 晋级门 | `test_consultant_sft_gate.py` |
| purpose_bind | `test_consultant_purpose_bind.py` |
| 域桥扫描 | `test_domain_evolution_bridge.py` |
| 策展轨迹 | `test_trajectory_curated.py` / `test_consultant_sft_loop.py` |

实现落点：`core/apps/digital_human/service/evolution_*.py`、`domain_evolution_bridge.py`、`consultant_purpose_bind.py`、`consultant_sft_gate.py`。

---

## 7. 文档地图

| 层 | 文件 |
| --- | --- |
| 产品 | [`小朱产品定义.md`](../../../../docs/products/digital-human/小朱产品定义.md) |
| 能力契约 | [`XIAOZHU.md`](./XIAOZHU.md) |
| 运行迭代 | [`RUNTIME.md`](./RUNTIME.md) |
| 演进 | **本文** |
