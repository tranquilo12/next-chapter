---
title: "Document Title Here"
subtitle: "An optional subtitle for the title page"
eyebrow: "Research Report"
date: "Last updated 5 July 2026"
# author: "Author Name"
# footer: "Optional. Defaults to the title above."
# organization: "Optional — below subtitle, muted sans"
# docnumber: "Optional — upper-right of title page"
# confidential: "Optional — upper-right tracked label"
# contact: "Optional — bottom of title page, muted"
# palette: "default"  # or "conservative" for muted blue/slate
---

::: {.callout title="At a glance"}

**What this is.** A one-paragraph orientation for the reader. The callout renders as a tinted panel with a saffron rule.

**Use it** for a short scope or status summary at the top of the document.

:::

## First Section {#first-section}

Regular prose goes here. Top-level sections use `## Title {#id}`. Numbering is supplied automatically, so you never write it — reorder sections freely.

[Margin notes sit in the wide right margin. Put the aside at the very start of a prose paragraph, and only next to plain prose, never next to a table or diagram.]{.aside} This paragraph shows a Tufte-style margin note written as a semantic `.aside` span. Any [internal link](#first-section) inside it resolves natively.

### A subsection

Subsections (`###`) are unnumbered and get a saffron tick. Use `####` for a third level.

## A Section With a Diagram {#diagram-section}

### Records and decisions

![Four groups of source systems feed the evidence layer. Workflow controls the approved change.](../docs/diagram-assets/main-federated-architecture.pdf){#fig-system alt="Source records feed Connectivity. The canonical graph supplies agents. Workflow directs an approved change to the system of record." layout="landscape"}

Use a vector figure when the positions and connections carry meaning. Keep its PDF and SVG together. When you copy this template, copy both files to your source directory. Update the figure path to that copy.

## A Section With a Story and a Gate {#story-section}

### Story S3.1 — Do the thing

**Tasks**

- [ ] First task.
- [ ] Second task.

**Acceptance criteria**

- [ ] What must be true to call it done.

::: {.gate}

```bash
uv run pytest tests/test_thing.py
```

:::

For a narrative sequence of steps, use a `.story-sequence` around an ordered list; each item's leading **bold phrase** names the point:

::: {.story-sequence}

1. **Asset signal.** A quay crane shows abnormal vibration during a high-volume window. See the [first section](#first-section).
2. **Specification ambiguity.** The part has three descriptions across the work order, quote, invoices, and item master.
3. **Financial consequence.** The order, delay, and accessorial charge must be judged together.

:::

## A Section With a Table {#table-section}

| Field | Meaning | Notes |
|-------|---------|-------|
| One | First column | Tables auto-wrap and span the full width. |
| Two | Second column | A paprika header band and zebra striping are applied. |

: Table caption goes here. Add `width="text"` or `width="full"` to override the automatic width choice. {#tbl-fields}
