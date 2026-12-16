# 小朱答法金标（xiaozhu_answer_gold）

把「用户点不对」的高频错题收成夹具：问句 + pageData(+近轮) → **确定性答法**（DOM/pageData 实况）或 **不定稿**（`expect_none`，交给 Agent+知识层）/ 核对门 → 必含/禁含。

**名词表 / 人工答法包短路已退役**：词义类题（观察草稿、智能澄清等）须 `expect_none`，禁止再靠 `guideGlossary` 定稿。

含**全站画面定向**金标（`where_am_i_*` / `screen_howto_purpose_plus_dom`）：有 route/页名/本页目的 + DOM 即可定稿「在哪/怎么用」，不要求每页手写 can。

默认 **guides_match_only**，不调 LLM。与 `test_xiaozhu_answer_gold.py` 同源；评测中心「验管道」→ runner「小朱答法金标」/ CLI / §12 验收共用本目录。全过 ≠ 热路径准确率（`accuracy_claim=false`）。

**答法原则门禁（评测中心可见）**：`eval_hotpath_*` / `eval_screen_howto_no_capabilities_dump` 等题用 `forbid_contains` 拦 `CAPABILITIES AUTO-STATS`、`高级 →`；capability pack 同题带 `principle_gate` + live `forbid_substrings`，Regression「Run live smoke」优先跑这些 holdout。

**全面盘点不在本目录**：看 `workspace_seeds/eval/xiaozhu_capability/`（XIAOZHU_V1_CAPS×配额）与评测中心 advanced「小朱 Regression」。本包是 smoke；薄 B live holdout 在 capability pack 的 `runtime: live` 题。

## 安装到运行时目录

```bash
python3 scripts/eval_xiaozhu_answer_gold.py --install-seeds
# → ~/.aiplat/eval/xiaozhu_answer_gold/ 与 tenants/eval-v1/...
```

## 一键跑（无 LLM）

```bash
python3 scripts/eval_xiaozhu_answer_gold.py \
  --gold-dir aiPlat-core/workspace_seeds/eval/xiaozhu_answer_gold

# 或装种子后：
python3 scripts/eval_xiaozhu_answer_gold.py --tenant-id eval-v1
```

## 夹具字段

| 字段 | 说明 |
|------|------|
| `mode` | `guides`（默认）或 `verify_gate` |
| `question` / `page_data` / `dialogue` | 问句、本轮实况、近轮指代 |
| `expect_contains` / `forbid_contains` | 必含 / 禁含子串 |
| `expect_none` | 必须不定稿（`try_answer_from_page_guides` 返回 None） |
| `answer` / `evidence` / `retry_answer` | `verify_gate` 用 |
| `expect_ok` / `expect_fallback` / `expect_retried` | 核对门布尔断言 |

## API

- `POST /api/platform/apps/eval/xiaozhu-answer-gold/evaluate`
- `GET  /api/platform/apps/eval/xiaozhu-answer-gold/reports`
