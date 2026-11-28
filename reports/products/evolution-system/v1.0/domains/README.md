---
doc_type: Index
doc_id: EVO_SYS_V10_DOMAINS_DIR
status: draft
purpose: 系统进化域机读目录入口
last_reviewed: 2026-11-28
---

# domains/ — 系统进化域目录

| 文件 | 说明 |
|---|---|
| [catalog.yaml](./catalog.yaml) | 全量 `D.*` 机读草案（Organ/Genome/Health） |
| [../system-evolution-domains.md](../system-evolution-domains.md) | 叙述权威（人读） |

```bash
# 仅检查 YAML 可解析（不改程序、不做认证）
python3 -c "import yaml; yaml.safe_load(open('reports/products/evolution-system/v1.0/domains/catalog.yaml')); print('ok', len(yaml.safe_load(open('reports/products/evolution-system/v1.0/domains/catalog.yaml'))['domains']), 'domains')"
```

`catalog.yaml` ≠ 已写入 Genome Registry；`genomes_registered` 为文档盘点，以代码 Registry 为准发生冲突时开 ADR。
