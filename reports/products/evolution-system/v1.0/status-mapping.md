---
doc_type: Reference
doc_id: EVO_SYS_V10_STATUS_MAP
status: draft
authority: supporting
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: Candidate 状态机与数字人台账状态映射（EV02）；对齐附录 C.1–C.4
---
# 状态映射 SSOT（文档）

## 1. 规范态（附录 C · 互换 UPPERCASE）

```text
DRAFT → REGISTERED → EVALUATING → RANKED
  → SAFETY_PASSED | SAFETY_REJECTED
  → HUMAN_GATE
  → APPROVED | HUMAN_REJECTED
  → [EXPIRED | SUPERSEDED]
  → CANARY → PRODUCTION
  → RETIRED | ROLLED_BACK
```

迁移守卫与终态：附录 **C.3**。批准时效：附录 **C.4**。

## 2. evo_compute 存储态（小写 · 当前事实）

实现：`aiPlat-core/core/harness/evo_compute/status.py` → `CANDIDATE_STATUSES`。

| 附录 C | 实现存储（现状） | 备注 |
|---|---|---|
| DRAFT | `draft` | |
| REGISTERED | `registered` | |
| EVALUATING | `evaluating` | |
| RANKED | `ranked` | |
| SAFETY_PASSED | `safety_passed` | |
| SAFETY_REJECTED | `safety_rejected` | **已分词**；裸 `rejected` 自 pre-HG 态自动映射 |
| HUMAN_GATE | `human_gate` | |
| HUMAN_REJECTED | `human_rejected` | **已分词**；台账亦写 `HUMAN_REJECTED` |
| APPROVED | `approved` | 台账已写 `approval_expires_at`（默认 30d） |
| EXPIRED | `expired` | `expire_approved_candidate`；可回 `human_gate` |
| SUPERSEDED | `superseded` | `supersede_approved_candidate` → retired |
| REJECTED（历史） | `rejected` | 仍可读；`advance`/`map_legacy_reject` 分词到 SAFETY_/HUMAN_ |
| CANARY | `canary` | |
| PRODUCTION | `production` | |
| RETIRED | `retired` | |
| ROLLED_BACK | `rolled_back` | |

废除：`evaluated` → 必须拒绝（`abolished_status_evaluated`）。

## 3. 数字人进化台账（子集）

实现：`evolution_proposals.py`（`STATUS_*`）。

| 台账状态 | 映射到附录 C | 说明 |
|---|---|---|
| `DRAFT` | DRAFT | 少用 |
| `HUMAN_GATE` | HUMAN_GATE | 待批 |
| `APPROVED` | APPROVED | 已写 `approval_expires_at`（`decide_evolution_proposal` 默认 30 天） |
| `REJECTED` | 历史同义词 → 新写 `HUMAN_REJECTED` | 拒绝路径已优先 `HUMAN_REJECTED` |
| `HUMAN_REJECTED` | HUMAN_REJECTED | 人批拒绝正式态 |
| `APPLIED` | ≈ PRODUCTION 或 CANARY 表达完成 | **不是**全局生产路由；常 `production_write=false` |
| `EXPIRED` | EXPIRED | `expire_evolution_proposal`（批准 TTL） |
| `SUPERSEDED` | SUPERSEDED | `supersede_evolution_proposal` |
| `ROLLED_BACK` | ROLLED_BACK | 有界撤销 |

注意：台账 `APPLIED` ≠ 架构态 `production` 的「全局生产配置已切换」。对外说明必须带 `honesty_locks` 五字段。

## 4. 变迁纪律

- 新写互换 MUST 用 C.1 大写枚举；  
- MUST NOT 新写无来源 `REJECTED`；  
- PRODUCTION 前 MUST 经 HUMAN_GATE 且未 EXPIRED（附录 G.0）；  
- 细节迁移表以附录 C.3 为准；本文件只做实现对照。
