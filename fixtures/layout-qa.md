---
title: "Next Chapter Layout QA Fixture"
subtitle: "Portrait + landscape + table-width coverage"
date: "Last updated 6 July 2026"
footer: "Next Chapter QA"
---

## 1. Diagram coverage

### Portrait flow

```{.mermaid layout=portrait title="Portrait flow" note="Portrait title + note + explanation."}
%%{init: {"themeVariables": {"fontSize": "24px"}, "flowchart": {"padding": 18, "rankSpacing": 34}}}%%
flowchart TB
    A["Inbound request"] --> B["Policy check"]
    B --> C["Cited answer"]
    C --> D["Audit record"]
```

::: {.figure-meta}
Confirms portrait diagram placement with explicit metadata instead of a heuristic caption paragraph.
:::

### Landscape dependency map

```{.mermaid layout=landscape title="Landscape dependency map" note="Landscape note renders inline on the wide page."}
%%{init: {"themeVariables": {"fontSize": "24px"}, "flowchart": {"padding": 18, "nodeSpacing": 38, "rankSpacing": 34}}}%%
flowchart LR
    F0["Foundation"] --> F1["Operations"]
    F1 --> F2["Knowledge"]
    F2 --> F3["Assistant"]
    F3 --> F4["Remote access"]
    F4 --> F5["Approved actions"]
```

::: {.figure-meta}
Confirms the dedicated landscape page, inline note treatment, and explanation block on the rotated page.
:::

## 2. Table coverage

### Text-width lookup table

| Gate | Meaning | Evidence |
|------|---------|----------|
| G1 | Story is done | Story command passes |
| G2 | Epic is done | Story set passes |
| G3 | Local system is trusted | One cited founder answer |

::: {.figure-meta title="Text-width lookup table" width="text"}
Confirms that short lookup tables can stay in the text column.
:::

### Full-width matrix

| Phase | Owner | Inputs | Outputs | Risk |
|-------|-------|--------|---------|------|
| P1 | Ops | OAuth, repo state, test harness | stable local runner | token drift |
| P2 | Ops | Drive, Gmail, Sheets sync | operational alerts | stale cursors |
| P3 | Knowledge | sanitized docs, chunks, citations | cited local Q&A | retrieval misses |
| P4 | Assistant | local Q&A, policy rules | read-only agent turns | overconfident answers |
| P5 | Remote | endpoint auth, audit, hosted state | remote cited access | weak auth |
| P6 | Actions | approvals, dry-run previews, replay | approved mutations | unsafe writes |

::: {.figure-meta title="Full-width matrix" width="full"}
Confirms that denser tables can expand to the full Tufte span.
:::

### Breakable table

| Story | Focus | Gate | Evidence |
|-------|-------|------|----------|
| E0.1 | Refactor package layout | `uv run pytest tests/test_cli.py` | import paths stable |
| E0.2 | Normalize state store | `uv run pytest tests/test_state_store.py` | cursors persist |
| E0.3 | Harden OAuth path | `uv run pytest tests/test_auth.py` | token refresh works |
| E0.4 | Add run logging | `uv run pytest tests/test_reports.py` | audit rows written |
| E0.5 | Add fake services | `uv run pytest tests/test_fakes.py` | no live APIs touched |
| E1.1 | Review merge plan | `uv run pytest tests/test_merge_plan.py` | candidates scored |
| E1.2 | Execute merge safely | `uv run pytest tests/test_merge_execute.py` | dry-run default |
| E1.3 | Preserve provenance | `uv run pytest tests/test_provenance.py` | before/after IDs |
| E1.4 | Reconcile leftovers | `uv run pytest tests/test_reconcile.py` | leftover report |

::: {.figure-meta title="Breakable table fixture"}
Confirms that longer tables still promote to the breakable renderer when the estimated height warrants it.
:::
