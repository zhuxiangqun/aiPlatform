---
doc_type: Report
doc_id: EVO_SYS_V10_GENOME_FIELDS
status: measurement
authority: evidence
created: 2026-11-28
last_reviewed: 2026-11-28
purpose: EV01 附录 B ↔ genome_registry 字段对照；非 certified
---

# Genome 字段对照（EV01 测量）

> 对照附录 B.1 与 `aiPlat-core/core/harness/evo_compute/genome_registry.py` `_validate_genome` / `register_genome`。  
> **本表 ≠ `core_ready` / `certified`。**

| 附录 B | 规则 | 实现 | 判定 |
|---|---|---|---|
| `genome_id` | MUST | 缺 → `genome_id_required` | exists |
| `target` | MUST | 缺 → `target_required` | exists |
| `representation` | MUST | 缺 → `representation_required` | exists |
| `fields` | MUST 非空；项含 name/type | 空 → `fields_required`；项缺 name/type → `fields_*_required` | exists |
| `constraints` | SHOULD | 登记透传；不强制 | partial（未校验语义） |
| `owner` | MUST | 缺 → `owner_required` | exists |
| `evaluation_profile` | MUST | 缺 → `evaluation_profile_required` | exists |
| `rollback` | MUST | 缺 → `rollback_required` | exists |
| `mutable` | MUST bool | 缺 → `mutable_required`；非 bool → `mutable_must_be_bool` | exists |
| `risk_class` | SHOULD | 有值则须 `low|medium|high`（`risk_class_invalid`）；缺省 register `setdefault("low")` | exists（枚举） |
| `domain_id` | SHOULD `D.*` | 有则 `_DOMAIN_RE`；试点 specs 已填 | exists（试点）；跨宿主抽象仍缺 |

## 复现

```bash
rg -n "def _validate_genome|rollback_required|mutable_required|fields_name_required" \
  aiPlat-core/core/harness/evo_compute/genome_registry.py
PYTHONPATH=aiPlat-core python3 -m pytest \
  aiPlat-core/core/tests/unit/test_harness/test_evo_compute/test_evo_compute_g0.py \
  -q --tb=line
```

## 仍开放（不阻塞本对照）

- 跨宿主独立 GenomePort 抽象 / 真实第二宿主  
- `constraints` 运行时强制  
- 非作者 Gate 签字  
