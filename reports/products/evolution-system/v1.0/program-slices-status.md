---
doc_type: Report
doc_id: EVO_SYS_V10_PROGRAM_SLICES
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: 程序切片完成度盘点；非 Phase Gate 签字、非 core_ready
---

# 程序切片完成度（可完成项已收口）

> **明确不做/未做**：真人 RACI 签字、非作者 `core_ready`、真实第二宿主、`certified`、E5。

| 项 | 状态 | 说明 |
|---|---|---|
| EvolutionStatus 人批+实验 | ✅ 切片 | 账龄/拒绝原因/诚实锁/实验 Tab |
| EV16 实验台账 + Neg-UM | ✅ 切片 | Facade 默认 require；harness 套件 opt-in |
| EV17 RACI 校验 | ✅ 切片 | 角色桩；`signoff.filled=false` |
| EV18 冻结窗 | ✅ 切片 | 开关+审计+拦生产写 |
| EV19 演练证据 | ✅ 切片 | `drills/` + UI |
| EV12 生产写授权 | ✅ 切片 | Neg-PW + Canary |
| EV13 AIS Neg | ✅ 切片 | 禁 auto_repair 上线 |
| EV14 假宿主 | ✅ 切片 | stub；**无真实第二宿主** |
| EV15 试点 `domain_id` | ✅ 切片 | 三试点 specs 已标 `D.*` |
| N.2 负向套件 | ✅ 切片 | 绿 ≠ core_ready |
| OD2/OD3/OD9 | ✅ 关闭 | 健康文案 / 实验台账 / 30d 批准时效 |
| OD4 冻结权 | ✅ 关闭 | Owner ∪ security_veto；UI 提示允许角色 |
| OD5 第二宿主 | ✅ 关闭（Stub） | 无真实宿主；仅 `stub_host` |
| EV01 字段对照 | ✅ 测量 | [genome-fields-crosswalk.md](./genome-fields-crosswalk.md)；`risk_class` 枚举 |
| EV09 离散样例 | ✅ 文档+执行 | enum GA + 样例 JSON |
| EV02 拒绝分词 | ✅ 切片 | `safety_rejected` / `human_rejected` |
| EV06 血缘台账 | ✅ 切片 | `lineage_store` + GA 落盘 |
| EV13 AIS journal | ✅ 切片 | 本地检测台账（≠ 生产事件流） |
| 真实第二宿主 | ❌ | 尚无候选系统（OD5 已裁定 Stub） |
| RACI 真人签字 | ❌ | 阻塞 core_ready |
| 非作者复核 | ❌ | 阻塞 core_ready |

## 建议停点

本批又补了 EV02 分词 / EV06 血缘台账 / EV09 enum GA / EV13 AIS journal。  
**仍不可程序完成**：真人 RACI、非作者 `core_ready`、真实第二宿主、生产事件总线、E5。  
下一步：commit 或启动治理签字。
