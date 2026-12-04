---
doc_type: Report
doc_id: EVO_SYS_V10_PROGRAM_SLICES
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 程序切片完成度盘点；Gate 签字见 core-approval-record
---

# 程序切片完成度

> **已签**：RACI + 非作者 `core_ready` → [core-approval-record.md](./core-approval-record.md)。  
> **仍不做**：真实第二宿主、`certified`、生产 AIS 总线、E5。

| 项 | 状态 | 说明 |
|---|---|---|
| EvolutionStatus 人批+实验 | ✅ 切片 | 账龄/拒绝原因/诚实锁/实验 Tab |
| EV16 实验台账 + Neg-UM | ✅ 切片 | Facade 默认 require；harness 套件 opt-in |
| EV17 RACI 校验 | ✅ | 名册已签；`signoff.filled=true` |
| EV18 冻结窗 | ✅ 切片 | 开关+审计+拦生产写 |
| EV19 演练证据 | ✅ 切片 | `drills/` + UI |
| EV12 生产写授权 | ✅ 切片 | Neg-PW + Canary |
| EV13 AIS Neg | ✅ 切片 | 禁 auto_repair 上线 |
| EV14 假宿主 | ✅ 切片 | stub；**无真实第二宿主** |
| EV15 试点 `domain_id` | ✅ 切片 | 三试点 specs 已标 `D.*` |
| N.2 负向套件 | ✅ 切片 | 7/7；回执字段仍 ≠ 批准文书 |
| OD2/OD3/OD9 | ✅ 关闭 | 健康文案 / 实验台账 / 30d 批准时效 |
| OD4 冻结权 | ✅ 关闭 | Owner ∪ security_veto；UI 提示允许角色 |
| OD5 第二宿主 | ✅ 关闭（Stub） | 无真实宿主；仅 `stub_host` |
| EV01 字段对照 | ✅ 测量 | [genome-fields-crosswalk.md](./genome-fields-crosswalk.md)；`risk_class` 枚举 |
| EV09 离散样例 | ✅ 文档+执行 | enum GA + 样例 JSON |
| EV02 拒绝分词 | ✅ 切片 | `safety_rejected` / `human_rejected` |
| EV06 血缘台账 | ✅ 切片 | `lineage_store` + GA 落盘 |
| EV13 AIS journal | ✅ 切片 | 本地检测台账（≠ 生产事件流） |
| EV02 expired/superseded | ✅ 切片 | helpers + 变迁表 |
| EV03 Port Protocol | ✅ 切片 | `ports.py` + `StubHostAdapter` |
| EV05 honesty helper | ✅ 切片 | `with_honesty_locks` 关键回执 |
| EV06 DE/PSO lineage | ✅ 切片 | 与 GA 同台账 |
| EV07 claim_eligible | ✅ 切片 | `resolve_claim_eligible`；仅 dataset+significant |
| EV04 fitness 向量契约 | ✅ 切片 | `fitness_vector_fields` + rank honesty |
| EV04 fitness eval_bridge 草稿 | ✅ 切片 | `probe_fitness_eval_bridge`；`production_eval_bridged=false`（≠ Gate） |
| EV15 domain_id 告警 | ✅ 切片 | 缺 `domain_id` → `warnings`（不阻断） |
| EV02 台账 EXPIRED/SUPERSEDED | ✅ 切片 | `expire/supersede_evolution_proposal` |
| RACI 真人签字 | ✅ | Owner 朱向群 / Approver 朱莹 / Security 朱鸿林 |
| 非作者 `core_ready` | ✅ | Security 朱鸿林 + Architecture 朱莹；见批准记录 |
| 文书只读 API | ✅ | `get_evo_core_approval_status` + Status UI 文案 |
| 真实第二宿主 | ❌ | 尚无候选系统（OD5 已裁定 Stub） |
| `certified` | ❌ | 未授予 |
| E5 | ❌ | 禁止宣称 |

## 建议停点

治理签字已落：`core_ready` 可按批准记录宣称。  
**仍不可宣称**：`certified`、E5、生产 AIS 总线、真实第二宿主。

### 程序切片冻结（2026-12-04）

EV20 P-prog + EV04 P4-min/bridge 已合入后 **停刀**：等非作者 **P4 Gate**；`production_eval_bridged` 恒 false。  
见 CHANGELOG `1.0.0+freeze1`；harness-os 并行冻结见 `ARCHITECTURE_STATUS.md`「残差冻结」。
