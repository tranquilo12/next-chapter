---
title: "Next Chapter Layout QA Fixture"
subtitle: "Portrait + landscape + table-width coverage"
date: "Last updated 6 July 2026"
footer: "Next Chapter QA"
---

## Diagram coverage {#diagram-coverage}

### Portrait flow

```{.mermaid #fig-portrait layout=portrait title="Portrait flow" note="Portrait title + note + explanation." caption="Confirms portrait diagram placement with explicit metadata instead of a heuristic caption paragraph." alt="A four-step vertical flow: inbound request, policy check, cited answer, audit record."}
%%{init: {"themeVariables": {"fontSize": "24px"}, "flowchart": {"padding": 18, "rankSpacing": 34}}}%%
flowchart TB
    A["Inbound request"] --> B["Policy check"]
    B --> C["Cited answer"]
    C --> D["Audit record"]
```

### Landscape dependency map

```{.mermaid #fig-landscape layout=landscape title="Landscape dependency map" note="Landscape note renders inline on the wide page." caption="Confirms the dedicated landscape page, inline note treatment, and explanation block on the rotated page." alt="A six-node left-to-right dependency chain from foundation to approved actions."}
%%{init: {"themeVariables": {"fontSize": "24px"}, "flowchart": {"padding": 18, "nodeSpacing": 38, "rankSpacing": 34}}}%%
flowchart LR
    F0["Foundation"] --> F1["Operations"]
    F1 --> F2["Knowledge"]
    F2 --> F3["Assistant"]
    F3 --> F4["Remote access"]
    F4 --> F5["Approved actions"]
```

## Table coverage {#table-coverage}

### Text-width lookup table

| Gate | Meaning | Evidence |
|------|---------|----------|
| G1 | Story is done | Story command passes |
| G2 | Epic is done | Story set passes |
| G3 | Local system is trusted | One cited founder answer |

: Text-width lookup table. Confirms that short lookup tables can stay in the text column. {#tbl-lookup width="text"}

### Full-width matrix

| Phase | Owner | Inputs | Outputs | Risk |
|-------|-------|--------|---------|------|
| P1 | Ops | OAuth, repo state, test harness | stable local runner | token drift |
| P2 | Ops | Drive, Gmail, Sheets sync | operational alerts | stale cursors |
| P3 | Knowledge | sanitized docs, chunks, citations | cited local Q&A | retrieval misses |
| P4 | Assistant | local Q&A, policy rules | read-only agent turns | overconfident answers |
| P5 | Remote | endpoint auth, audit, hosted state | remote cited access | weak auth |
| P6 | Actions | approvals, dry-run previews, replay | approved mutations | unsafe writes |

: Full-width matrix. Confirms that denser tables can expand to the full Tufte span, and exercises the operational variant (filled header + zebra). {#tbl-matrix width="full" variant="operational"}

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

: Breakable table fixture. Confirms that longer tables still promote to the breakable renderer when the estimated height warrants it. {#tbl-breakable}

### Decimal-aligned numeric columns

| Line item | Qty | Unit price | Amount |
|:----------|----:|-----------:|-------:|
| Quay crane inspection | 2 | 4,120.00 | 8,240.00 |
| Accessorial handling | 14 | 96.50 | 1,351.00 |
| Expedited freight | 1 | 12,400.75 | 12,400.75 |

: Decimal-aligned numeric columns. Columns 2–4 are declared numeric, so siunitx aligns them on the decimal point (Qty aligns as integers, prices/amounts on the point); the first column stays left text. Falls back to right-aligned text where siunitx is unavailable. {#tbl-numeric width="text" numeric="2,3,4"}

### Native caption and cross-reference

| Gate | Meaning | Evidence |
|------|---------|----------|
| G1 | Story is done | Story command passes |
| G2 | Epic is done | Story set passes |

: Gate evidence with a native Pandoc caption. {#tbl-native-caption}

The [gate-evidence table](#tbl-native-caption) is referenced by its native
identifier, which resolves because the filter emits both a `\hypertarget` and a
`\label` for the table's id and promotes the native caption to the table title.

### Column-spanning header (grid table)

+-------------------+---------------------------------------+
| Source            | Signals                               |
+===================+==================+====================+
| Asset lane        | Vibration        | Temperature        |
+-------------------+------------------+--------------------+
| Commercial lane   | Quote drift      | Invoice mismatch   |
+-------------------+------------------+--------------------+

: Column-spanning header. Confirms that a header cell spanning two columns renders through `\multicolumn` with the ampersand count intact — the "Signals" heading covers both signal columns, and the body rows below stay aligned. {#tbl-span width="text"}

## Semantic constructs {#semantic-constructs}

### Aside, story sequence, and gate

[See the [diagram coverage](#diagram-coverage) section.]{.aside} This paragraph
carries a semantic margin note written as a bracketed `.aside` span, replacing
the old raw margin-note macro. The link inside resolves natively.

::: {.story-sequence}

1. **Asset signal.** A quay crane shows abnormal vibration during a high-volume window. See the [table coverage](#table-coverage) section.
2. **Specification ambiguity.** The part has three descriptions across the work order, quote, invoices, and item master.
3. **Financial consequence.** The order, delay, and accessorial charge must be judged together.

:::

::: {.gate}

```bash
uv run next-chapter-qa --profile digital fixtures/layout-qa.md
```

:::

### Explicit page break

The `.pagebreak` fenced div below forces a `\clearpage`; the heading that
follows it must start at the top of a fresh page.

::: {.pagebreak}
:::

### After the page break {#after-pagebreak}

This heading confirms the explicit page-break escape hatch: it should appear at
the top of a new page, not derived from any section number.
