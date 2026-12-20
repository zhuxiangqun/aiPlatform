---
doc_type: Architecture
doc_id: MODEL_CAPABILITY_PROFILE_SSOT_A1B2C3
last_reviewed: 2026-12-20
status: active
authority: supporting
---
# ADR: Model Capability Profile SSOT

**Status**: Accepted (2026-12-20)  
**Scope**: infra model selection (`unified_pipeline` / `_score_model`)

## Decision

Rich capability profiles used for scoring (`reasoning_quality`, `weakness_areas`,
`strength_areas`, `context_window`, `hallucination_rate`, `routing_rules`) merge
through a single API:

`infra.management.model.capability_profile`

| Priority | Source | Store |
|:--------:|--------|--------|
| 1 (highest) | `human_review` field patches | `adapters.metadata_json.capability_profile._layers.human_review` |
| 2 | `evidence` patches (empty content / `finish_reason=length`, …) | `…_layers.evidence` |
| 3 | YAML seed (exact/fuzzy name) | `llm_profile.yaml` → `model_capabilities` |
| 4 | `discovered` heuristic (management add/scan) | `…_layers.discovered` or `~/.aiplat/model_capability_profiles.json` |
| 5 (lowest) | Empty defaults | in-module `_EMPTY_DEFAULTS` |

Coarse tags (`["chat","reasoning"]`) stay on `adapters.capabilities_json` for
type filtering only — they are **not** the quality score SSOT.

## Non-goals

- No `agent_id` / business-role branching for model pick
- No Eval Case Bank claim writeback into routing SSOT (orthogonal fixture pack)
- No new adapters table columns this batch (`metadata_json` already exists)

## Phase 3 (done)

- Removed `model_overrides.code_gen: deepseek-chat` (no purpose→model name prefer).
- Calibrated YAML seeds: `deepseek-reasoner` / `deepseek-v3` /
  `deepseek-v4-pro` declare `structured_file_output` (and reasoner also
  `code_generation`) so `code_gen` filters via capability SSOT, not point-naming.

## Discovered seed (management backfill)

- `infer_capability_seed(name, provider, type, size)` → heuristic profile
  (size/name tags; no agent_id).
- `ensure_capability_profile` / `ensure_capability_profiles_for_models` write
  `discovered` layer when no YAML **exact** name seed.
- Merge: defaults < discovered < yaml (exact/fuzzy) < evidence < human_review.
- Wired: `ModelManager.add_model`, local scan sync, `list_models` refresh,
  `AdapterManager.create_adapter`, `POST /api/infra/models/ensure-capability-profiles`.
- Fallback store: `~/.aiplat/model_capability_profiles.json` when no adapter row.

## Arena ranking → YAML coarse seeds (offline)

- Script: `aiPlat-infra/scripts/sync_capability_from_arena.py` +
  `config/infra/model_arena_name_map.yaml`.
- Refreshes only `reasoning_quality` / `semantic_understanding` (+ `# ranking_ref`
  comments). **Never** auto-writes `weakness_areas` (local evidence stays SSOT).
- Default dry-run; `--write` persists. Not used at select-model runtime.

## Add Model catalog (management)

- Committed SSOT: `aiPlat-infra/config/infra/provider_models.json`
  (not under gitignored `data/`).
- `GET /api/infra/models/provider-models` prefers env override → config →
  local `data/` override.

## Consumers

- `ModelManager._capability_profile_for` → `_filter_capability` / `_score_model` /
  `_within_quality_band` / `get_model_tier` / `select_by_purpose_list`
- Core evidence hook: `model_injection.note_model_capability_evidence` →
  `upsert_capability_profile(source=evidence)`

## Verify

```bash
pytest aiPlat-infra/infra/tests/unit/test_capability_profile.py \
  aiPlat-infra/infra/tests/unit/test_model_selection.py -q
# catalog readable from config/
python3 -c "import json; from pathlib import Path; p=Path('aiPlat-infra/config/infra/provider_models.json'); d=json.loads(p.read_text()); assert 'deepseek' in d"
```
