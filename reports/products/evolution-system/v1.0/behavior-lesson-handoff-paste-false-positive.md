---
doc_type: Report
doc_id: EVO_BEHAVIOR_HANDOFF_PASTE_FP
status: measurement
authority: evidence
created: 2026-12-05
purpose: EV20——粘贴验收口径问「这些就是计划吗」误跳应用工厂部署；非 certified
---

# 行为教训：handoff 勿被粘贴正文里的「部署」触发

## 触发

1. 问计划是否已生成 → 答对。  
2. 粘贴一期宣称边界，问「这些就是计划吗？」→ 答「不是，是验收口径」✅  
3. 却尾缀「下一步请到应用工厂 · 部署/签收」+ handoff 卡 ❌  

## 根因

`classify_operational_handoff` 全句子串匹配裸词「部署」；需求里的「部署分期」误命中。

## 修复

- 长粘贴只扫**末行追问**  
- 部署类改为动作短语（帮我部署/部署上线…），去掉裸「部署」  
- 「应用工厂」改为「打开/去/进应用工厂」，避免百科问法误跳  
