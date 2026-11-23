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

## First Section {#first-section desc="Show the heading, body text, and margin note."}

Write the body text here. Give each main section an ID and a short description. The toolkit numbers the sections.

[Margin notes sit in the wide right margin. Put the aside at the very start of a prose paragraph, and only next to plain prose, never next to a table or diagram.]{.aside} This paragraph shows a Tufte-style margin note written as a semantic `.aside` span. Any [internal link](#first-section) inside it resolves natively.

### A subsection

Subsections (`###`) are unnumbered and get a saffron tick. Use `####` for a third level.

## A Section With a Diagram {#diagram-section desc="Show a vector figure with a caption and text alternative."}

The diagram shows how records reach the evidence layer.

![Four groups of source systems feed the evidence layer. Workflow controls the approved change.](../docs/diagram-assets/main-federated-architecture.pdf){#fig-system alt="Source records feed Connectivity. The canonical graph supplies agents. Workflow directs an approved change to the system of record." layout="landscape"}

Use a vector figure when the positions and connections carry meaning. Keep its PDF and SVG together. When you copy this template, copy both files to your source directory. Update the figure path to that copy.

## A Section With a Story and a Gate {#story-section desc="Show an ordered list and a command."}

### Story S3.1 — Do the thing

**Tasks**

- [ ] First task.
- [ ] Second task.

**Acceptance criteria**

- [ ] What must be true to call it done.

::: {.gate}

```bash
pandoc --version
```

:::

For a narrative sequence of steps, use a `.story-sequence` around an ordered list; each item's leading **bold phrase** names the point:

::: {.story-sequence}

1. **Asset signal.** A quay crane shows abnormal vibration during a high-volume window. See the [first section](#first-section).
2. **Specification ambiguity.** The part has three descriptions across the work order, quote, invoices, and item master.
3. **Financial consequence.** The order, delay, and accessorial charge must be judged together.

:::

## A Section With a Table {#table-section desc="Show a captioned table with a fixed width."}

| Field | Meaning | Notes |
|-------|---------|-------|
| One | First column | The table fits the text column. |
| Two | Second column | The caption explains the table. |

: The table lists fields and their meanings. {#tbl-fields width="text"}
