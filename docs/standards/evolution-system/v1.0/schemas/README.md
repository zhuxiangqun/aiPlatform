---
doc_type: Index
doc_id: EVO_SYS_V10_SCHEMAS
status: active
purpose: 进化系统 v1.0 机读 Schema 入口
owner: 朱向群
version: 1.0.0
last_reviewed: 2026-11-28
effective_date: 2026-12-12
---

# schemas/（已批准）

| 文件 | 内容 |
|---|---|
| `evolution-system.v1.0.schema.json` | 根 `schema_kind` + `allOf/$ref`；`$defs` 含 domain_id 枚举、honesty_locks×5、candidate 状态机、genes 结构化值、experiment、approval_record |
| `manifest-v1.0.json` | Schema 清单（`status: draft`） |
| `conformance-checklist.yaml` | 附录 N 机读（EV01–EV19；measurement 对齐 N.1） |
| `conformance/` | 批准记录（pending）+ [README](./conformance/README.md) |
| `validate_schemas_v1.0.py` | **jsonschema 校验示例** + `D.exce` 负例（≠ 实现认证） |

字段权威：`../normative-appendix.md`。Schema 草案 ≠ 标准批准 ≠ 实现 certified。

示例（非 schema 强制用例）：`../../../../reports/products/evolution-system/v1.0/examples/`。

### 依赖

校验脚本需要 **`jsonschema`（Draft 2020-12）**：

```bash
python3 -m pip install 'jsonschema>=4.18'
python3 docs/standards/evolution-system/v1.0/schemas/validate_schemas_v1.0.py
```

未安装时脚本会以非零退出并打印安装提示（不再裸抛 `ModuleNotFoundError` 却声称「可跑通」）。
