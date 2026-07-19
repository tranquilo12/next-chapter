---
title: "Next Chapter Tagging Fixture"
subtitle: "Structure-tree coverage for the accessible profile"
author: "Next Chapter QA"
date: "Last updated 19 July 2026"
footer: "Next Chapter Accessible QA"
eyebrow: "Accessible pilot"
---

This fixture is the veraPDF gate for the `accessible` profile. It deliberately
exercises every construct that must map into the tagged PDF's structure tree:
nested headings (reading order), an inline aside, an editorial table with a
header row and decimal-aligned numeric columns (table navigation), a task list
with checkboxes, a figure carrying an `alt=` description (text alternative), and
a callout block. Build it with `--profile accessible` and validate with veraPDF:

```sh
./build-pdf.sh --profile accessible fixtures/tagging.md out.pdf
verapdf -f ua2 out.pdf
```

The gate: `pdfinfo` reports `Tagged: yes` + `Metadata Stream: yes`, and veraPDF
passes the ua2 (PDF/UA-2) profile's machine-verifiable rules.

## Reading order and headings {#headings}

This first section verifies heading structure. The section title above is a
level-one heading; the two subsections below are level two and their child a
level three, so a screen reader should announce a clean H1 → H2 → H3 nesting.
[This inline aside sits in the reading flow as a muted parenthetical on the
accessible path, never as an out-of-flow margin note.]{.aside} The paragraph
continues after the aside so the reading order is unambiguous.

### A third-level heading {#nested}

Body text under a level-three heading. It confirms that the deepest heading the
document model uses still tags as a heading and not as ordinary body text.

## A table with a header and numeric columns {#table}

The table below is the table-navigation and table-semantics check. It has a
header row and three decimal-aligned numeric columns; the accessible profile
forces the editorial variant (booktabs rules, no fill), which is the
tagging-friendlier of the two Next Chapter variants.

| Region | Vessels | Throughput | Utilisation |
|:-------|--------:|-----------:|------------:|
| North  | 12      | 4,120.00   | 87.40       |
| South  | 8       | 2,940.50   | 72.10       |
| East   | 15      | 6,010.75   | 91.25       |
| West   | 9       | 3,205.00   | 68.90       |

: Regional throughput. A header row labels four columns; columns two through four
carry decimal-aligned quantities so a reader can compare them down the column.
{#tbl-regions numeric="2,3,4"}

A paragraph after the table confirms the flow resumes cleanly below it.

## A task list {#tasks}

Task-list checkboxes must render as list items, not stray math markers:

- [x] A completed item, marked done.
- [ ] An open item, still to do.
- [x] Another completed item.

## A figure with a text alternative {#figure}

The figure below is the text-alternative check. The diagram is flattened to
vector paths, so its image is marked as a decorative artifact and the `alt=`
description is emitted as real, tagged text a screen reader can read.

![A federated architecture in which source systems feed an evidence-and-data
plane, which feeds a process-and-control plane, while authority is retained by
the systems of record.](docs/diagram-assets/main-federated-architecture.pdf){#fig-arch
alt="A federated architecture: source systems feed an evidence and data plane, which feeds a process and control plane, with authority retained by the systems of record." layout="portrait"}

## A callout block {#callout}

::: {.callout title="At a glance"}
Callout blocks degrade to a titled paragraph block with a colour rule on the
accessible path — no `tcolorbox` internals for the tagger to choke on, and the
content stays in reading order.
:::

The document ends here, having exercised headings, an inline aside, an editorial
numeric table, a task list, an artifacted figure with a text alternative, and a
callout — the full structure-tree surface the accessible profile must tag.
