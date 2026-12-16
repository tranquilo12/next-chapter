---
title: "Document Title Here"
subtitle: "An optional subtitle for the title page"
eyebrow: "Technical Brief"
date: "Last updated 16 December 2026"
# author: "Author Name"
# footer: "Optional. Defaults to the title above."
# organization: "Optional — below subtitle, muted sans"
# docnumber: "Optional — upper-right of title page"
# confidential: "Optional — upper-right tracked label"
# contact: "Optional — bottom of title page, muted"
# palette: "default"  # default | conservative | ledger-leaf | saffron | riso
# edition: "reader"   # optional compact editorial edition (with saffron or riso)
---

::: {.callout title="At a glance"}

**What this is.** A one-paragraph orientation for the reader. The callout renders as a tinted panel with an accent rule.

**Use it** for a short scope or status summary at the top of the document.

:::

## First Section {#first-section desc="Show the heading, body text, and margin note."}

Write the body text here. Give each main section an ID and a short description. Next Chapter numbers the sections and populates the annotated table of contents automatically.

[Margin notes sit in the wide right margin. Put the aside at the very start of a prose paragraph, and only next to plain prose, never next to a table or diagram.]{.aside} This paragraph shows a Tufte-style margin note written as a semantic `.aside` span. Any [internal link](#first-section) inside it resolves natively.

### A subsection

Subsections (`###`) are unnumbered and get an accent tick. Use `####` for a third level.

## A Section With a Diagram {#diagram-section desc="Show a vector figure with a caption and text alternative."}

The diagram shows how one Markdown source feeds the PDF build, HTML5 preview, and automated QA gates.

![One Markdown source and design token set drive typeset PDF, self-contained HTML5, and automated QA gates.](../fixtures/diagram-assets/pipeline-architecture.pdf){#fig-system alt="Markdown source and design tokens enter the Pandoc AST and Lua filter pipeline, producing typeset PDF and HTML5 previews verified by automated QA gates." layout="landscape"}

Use a vector figure when node positions and connector routes carry meaning. Keep its PDF and SVG side by side with the same base name. When you copy this template into another repository, copy both files to your source directory and update the path.

## A Section With a Story and a Gate {#story-section desc="Show an ordered list and a command."}

### Story S1 — Verify the toolchain

**Tasks**

- [ ] Lint the source document against the Next Chapter AST rules.
- [ ] Build the PDF and checked HTML5 preview.

**Acceptance criteria**

- [ ] Both outputs compile cleanly with zero missing headings or captions.

::: {.gate}

```bash
pandoc --version
```

:::

For a narrative sequence of steps, use a `.story-sequence` around an ordered list; each item's leading **bold phrase** names the point:

::: {.story-sequence}

1. **Author once.** Write plain semantic Markdown with YAML front matter and `.aside` margin notes. See the [first section](#first-section).
2. **Validate structure.** Run `next-chapter lint` to check heading order, internal links, and figure metadata before compiling.
3. **Verify output.** Run `next-chapter qa` to confirm clean page breaks, embedded fonts, and zero overflow boxes.

:::

## A Section With a Table {#table-section desc="Show a captioned table with a fixed width."}

| Field | Meaning | Notes |
|-------|---------|-------|
| One | First column | The table fits the text column. |
| Two | Second column | The caption explains the table. |

: The table lists fields and their meanings. {#tbl-fields width="text"}
