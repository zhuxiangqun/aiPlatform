# xiaozhu.capability Case Bank

小朱 Subject 能力题库（A：配额矩阵权威面）。

- **smoke**：`profile.xiaozhu.smoke.v1` — fixture match-only
- **regression**：`profile.xiaozhu.regression.v1` — XIAOZHU_V1_CAPS×5 库存盘点
- **薄 B**：`runtime: live` 题 ≤8，真调 generate_answer；claim=false
- **答法原则门禁**：`principle_gate: true` 题（如热路径/禁 CAPABILITIES）优先进 live smoke；所有 live 默认禁 `CAPABILITIES AUTO-STATS` / `高级 →`

≠ 热路径准确率；≠ 评测生成应用 runs_eval。

验管道 runner「小朱答法金标」仍跑 `xiaozhu_answer_gold` smoke；本包供 Regression 盘配额 + 原则违规可见回归。
