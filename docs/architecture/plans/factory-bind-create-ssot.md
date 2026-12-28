---
doc_type: Architecture
title: 应用工厂 Bind→Create 复用模型（废止 Path0 特权叙事）
status: active
authority: design-target
language: zh-CN
created: 2026-12-28
updated: 2026-12-28
doc_id: FACTORY_BIND_CREATE_SSOT
purpose: 工厂复用唯一模型；媒体降为普通可 bind Skill；与迭代 A/B/C 实现对齐
scope_in: 工厂团队 SOP、BOM/落盘/inventory、HITL 预审、补 BOM 工具
scope_out: 不改 Path0 handler 业务语义；不一次删除媒体 pack
---

# 应用工厂 — Bind→Create SSOT

## 1. 一句话

**复用 = 平台能力 + 已登记 Agent/Skill/Tool/MCP/Workflow**；无第三套「Path0 物理学」。

## 2. 唯一复用模型

```
平台能力（编排 / 门禁 / 测真运行时 / 存储…）
        │
        ▼
资产目录 SSOT：Agent · Skill · Tool · MCP · Workflow
        │
        ▼
工厂跑批：每个能力 → bind（已有资产）| create（BOM 开单 + 落盘 + 可选晋升）
```

媒体 handler（原 Path0）= **平台 Skill 资产子集**（`list_factory_bindable_assets`），不是工厂特例宇宙。

## 3. 硬门禁（已接线摘要）

| 规则 | 实现 |
|------|------|
| 落盘 ⊆ BOM；仅落盘阻断 + 一键补开 | `list_factory_app_asset_inventory` / `backfill_capability_bom` / deploy 门 |
| AE sync 回写 BOM | `sync_architecture_from_agent_app` |
| invoke 写回（A soft / B 可 hard） | sanitize + `finalize_upstream_test_cases` |
| HITL 自动预审（参谋非法官） | `factory_hitl_prereview` |
| Harness 禁媒体 Skill 实名 | `check_capability_asset_lifecycle_gates` + media debt ratchet |

## 4. 旧项目补开 BOM

```bash
python3 scripts/factory_backfill_bom.py --project <project_id>
# 或 --app <app_name> --arch <path/to/architecture.json>
```

## 5. 相关文档

- [`harness-media-pack-decouple.md`](./harness-media-pack-decouple.md) — 媒体包与 harness 解耦立约  
- [`capability-asset-unified-lifecycle.md`](./capability-asset-unified-lifecycle.md) — admit / BOM 生命周期  
