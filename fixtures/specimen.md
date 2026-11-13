---
title: "Format Specimen"
subtitle: "A guide to the document constructs"
footer: "Format Specimen"
paper: letter
cover-plate: cardamom
sprig: off
---

## The reading path {#reading-path stage="Order" desc="The first section shows a heading, a note, and a link." part="Part I — Reading" plant="pepper"}

[This note sits in the margin.]{.aside} This specimen shows the constructs that an author can use in a report. The [table](#table) and the [figure](#figure) show two ways to present evidence.

::: {.callout title="Reader checkpoint"}
A callout keeps a short instruction near the related text.
:::

::: {.pagebreak}
:::

## Evidence and context {#evidence stage="Procurement" desc="Use evidence and context to support a decision."}

[Keep a source with its evidence.]{.aside} A report can state a question and then describe the evidence. The evidence can include a document, a record, or a measurement. A link can give the reader a route to a source.

Use [Pandoc documentation](https://pandoc.org/MANUAL.html) to examine the source format. The section on [controls](#controls) follows this section.

### Source record

The source record keeps the reference and the date together.

```text
record: checked
```

::: {.pagebreak}
:::

## Controls {#controls stage="Packet" desc="A control links an action to an accountable role."}

A control describes the condition that permits an action. It can also name the role that accepts the evidence. Short paragraphs keep the reading path clear.

::: {.callout title="Control"}
Check the evidence before you approve the action.
:::

::: {.pagebreak}
:::

## A table with a total {#table stage="Invoice" desc="A total row makes the sum clear."}

The table shows a small set of values and their sum. The total row has the same units as the rows above it.

| Item | Units |
|---|---:|
| First item | 12 |
| Second item | 8 |
| **Total** | **20** |

::: {.pagebreak}
:::

## A figure and its caption {#figure desc="The figure gives a visual view of a process."}

The figure uses a caption and alternative text. The caption states the subject of the figure.

![A procurement, finance, and evidence loop.](../docs/diagram-assets/main-procurement-loop.pdf){#fig-specimen alt="A procurement, finance, and evidence loop from operational need to invoice." layout="portrait" maxh="0.72"}

::: {.pagebreak}
:::

## A second part {#second-part desc="A part marker starts a new group of sections." part="Part II — Reference" plant="saffron"}

[This note identifies the group.]{.aside} A second Part can contain reference material. The Part marker gives the reader a clear change in subject.

::: {.pagebreak}
:::

## Lists and links {#lists stage="Review" desc="Lists put related items in a clear order."}

The items below describe a simple review path:

1. Find the evidence.
2. Check the source.
3. Record the decision.

The [reading path](#reading-path) gives the start of this specimen. The [figure](#figure) gives an example of a process model.

::: {.pagebreak}
:::

## End of the specimen {#end desc="The final section closes the reading path."}

The constructs in this specimen support headings, notes, callouts, tables, figures, and links. An author can select the constructs that fit the subject.

::: {.colophon}
**Colophon**

This specimen shows Ledger & Leaf.
:::
