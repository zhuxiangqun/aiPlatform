---
doc_type: Index
doc_id: README_C6AFE8
last_reviewed: 2026-11-30
status: active
authority: supporting
---
# Reference（参考）索引

> v2.4 参考目录。当前迁移期。

## 用途

- API 参考；
- 术语表；
- 模板；
- 非规范解释材料。

## 术语表（SSOT）

全工作区文档术语解释的**唯一入口**：

- [`glossary.md`](./glossary.md) — **表格 SSOT**（含 dmesg/perf/ETW 等传统 OS 词）
- [`glossary_watch.yaml`](./glossary_watch.yaml) — 别名映射
- 守卫：`python3 scripts/check_glossary_sync.py --changed --ci`（pre-commit 硬拦 `glossary-need`）

其他文档禁止并行长定义；新专名同 PR 在表中追加一行。

## 子目录

```text
docs/reference/
  glossary.md          ← 术语 SSOT
  API/
  templates/
  explanatory/
```

## 边界

- 规范正文放 `docs/standards/`；
- 任务步骤放 `docs/guides/`；
- 生成报告放 `reports/`。
