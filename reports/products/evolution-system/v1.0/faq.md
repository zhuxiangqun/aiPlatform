---
doc_type: Guide
doc_id: EVO_SYS_V10_FAQ
status: draft
last_reviewed: 2026-11-28
---
# 进化系统文档 FAQ

### Q1. 「域」到底指什么？

**系统进化域 `D.*`**：生命体生理分区（执行、知识、评测…）。  
不是业务 ontology 域，也不是顾问界面上的七张目标卡。

### Q2. 那以前的「七域」怎么办？

降级为 **Health 切片**：七个 goal 分别挂到 `D.interaction/eval/fde/knowledge/evolution/memory/context`。  
UI 可保留，但文案应写「健康切片」，避免暗示系统只有七域。

### Q3. 基因是 Skill 吗？

不是。Skill 是器官；基因是已登记 Genome 白名单上的取值。  
关掉生命特征后的静态能力 ≈ Skill；不等于自动变成可进化 Gene。  
「哪种生命体该有哪些器官/基因/人批」见 [lifeform-organ-genome-gate-matrix.md](./lifeform-organ-genome-gate-matrix.md)。

### Q4. 进化系统能独立辅助任意系统吗？

能，作为**协处理器**；前提是宿主提供 Genome / Evaluate / Apply。  
不能无适配地进化黑盒。见宿主模板与假宿主 stub。

### Q5. 和 evo_compute 什么关系？

`evo_compute` 是当前实现底座；本标准包是符合性契约（草案）。  
冲突时：代码是事实；批准后的标准是目标；须 ADR 对齐。

### Q6. 现在改程序了吗？

文档完善阶段约定：**不改业务程序**。工作区若仍有早期七域实现的代码 diff，与本阶段文档任务分离。

### Q7. 何时算 certified？

附录 N：非作者批准 + 证据包。套件绿、文档全、草案批准都不等于 certified。

### Q8. 「如何管理进化」指什么？

不是再写一套算法，而是元治理：实验对象、预算、人批队列、冻结窗、回滚演练、RACI、管理 KPI。  
见 `evolution-management.md`、白皮书 §11、附录 L；符合项 EV16–EV19。

### Q9. 管理进化是不是等于放开门禁？

相反。管理是把可变面、实验与生产写变得**可见、可停、可审计**；禁止用管理流程关掉 HUMAN_GATE 或宪法域。

### Q10. 「文档完成」是不是标准已生效？

不是。`DOC_COMPLETE.md` 只表示**草案包可交评审**。  
仍须 ADR Accepted → 生效日 →（另轨）程序符合 → 非作者 `core_ready` / `certified`。
