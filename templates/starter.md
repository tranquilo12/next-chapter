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

## 1. First Section

Regular prose goes here. Top-level sections use `## N. Title`. The `N.` is stripped on build and the number is supplied automatically, so it only has to be *present*, not correct. Reorder freely.

`\aside{Margin notes sit in the wide right margin. Put the aside at the very start of a prose paragraph, and only next to plain prose, never next to a table or diagram.}`{=latex}This paragraph shows a Tufte-style margin note in action.

### A subsection

Subsections (`###`) are unnumbered and get a saffron tick. Use `####` for a third level.

## 2. A Section With a Diagram

### System sketch

```{.mermaid layout=portrait title="System sketch" note="Optional short margin note."}
%%{init: {"themeVariables": {"fontSize": "24px"}, "flowchart": {"padding": 18}}}%%
flowchart TB
    A["Input"] --> B["Process step"]
    B --> C["Output"]
```

::: {.figure-meta}
Use `figure-meta` immediately after a diagram or table when you want an explicit
explanation below it. Plain paragraphs after a diagram stay plain prose.
:::

Wide left-to-right diagrams read best as `layout=landscape` (their own true landscape page); tall top-to-bottom diagrams as `layout=portrait` (flows inline). Add `reflow=lr` only when you explicitly want a simple `flowchart TD/TB` compacted to left-to-right. The optional `%%{init}%%` first line is the per-diagram font and box-size dial, and the toolkit preserves it as written.

## 3. A Section With a Story and a Gate

### Story S3.1 - Do the thing

**Tasks**

- [ ] First task.
- [ ] Second task.

**Acceptance criteria**

- [ ] What must be true to call it done.

**Gate**

```bash
uv run pytest tests/test_thing.py
```

## 4. A Section With a Table

| Field | Meaning | Notes |
|-------|---------|-------|
| One | First column | Tables auto-wrap and span the full width. |
| Two | Second column | A paprika header band and zebra striping are applied. |
