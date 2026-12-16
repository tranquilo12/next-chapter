---
title: "Small Systems, Long Lives"
subtitle: "Plain-text publishing, legible margins, and documents built to outlast their tools"
eyebrow: "Editorial Essay"
date: "December 2026"
author: "Next Chapter Specimen"
footer: "Small Systems, Long Lives"
palette: riso
edition: reader
paper: letter
tables: flow
contentsintro: "Four short arguments for separating prose from layout — and verifying the printed page automatically."
---

## Why Plain Text Endures {#plain-text desc="Separate meaning from presentation so drafts survive tool churn."}

[Every proprietary page-layout file eventually becomes an archaeological artifact. Plain Markdown remains readable in any terminal fifty years later.]{.aside} Most technical writing dies inside binary slide decks or brittle web editors. When an author encodes hierarchy, margin notes, and tables as plain semantic Markdown, the text stays diffable in Git, reviewable in pull requests, and portable across print and web editions.

A clean dialect constrains just enough structure to make layout predictable. Headings declare logical levels instead of point sizes. Asides declare secondary commentary instead of manual text boxes. Semantic spans express meaning — a [measurable gain (+18.4 percent)]{.gain}, a [regression (−4.2 percent)]{.loss}, or a [caveat on sample size]{.caveat} — while the active palette decides the exact ink.

::: {.callout title="Core editorial principle"}

**Meaning lives in Markdown; appearance lives in tokens.** Switching a document from an executive report to a two-ink Tufte essay should require changing one front-matter line, never reformatting fifty pages by hand.

:::

## The Architecture of a Legible Margin {#legible-margin desc="Use wide margins for commentary instead of footnotes that break reading flow."}

[Side notes work best when kept short — forty to sixty words — and anchored directly beside the paragraph they illuminate.]{.aside} Footnotes force the eye to jump to the bottom of the page and hunt back for the lost line. Margin notes sit directly beside the sentence that triggered them, keeping context in peripheral vision while letting a focused reader glide past without interruption.

### Typography and measure

Long lines exhaust the eye during the return sweep from right to left. Holding the primary prose column around sixty-five characters per line improves comprehension and opens generous room beside it for commentary, citations, and compact indicators.

### Semantic ink without color dependence

Color should accelerate scanning without ever becoming the sole carrier of truth. Next to every colored metric, write the sign or status explicitly — for example, [✓ Promoted]{.verdict-pass} or [✗ Blocked]{.verdict-fail} — so the monochrome print profile and color-blind readers receive the identical judgment.

::: {.callout .caveat title="Scope boundary"}

Margin notes belong only beside plain prose paragraphs. Placing an aside directly next to a wide table or landscape figure risks crowding the gutter; place tables cleanly in their own vertical band instead.

:::

## Comparing Publishing Workflows {#workflow-comparison desc="Measure structural reliability across common document pipelines."}

The comparison below spans the full row (text column plus margin) so dense comparisons breathe without cramped wrapping or shrunk body type.

| Workflow | Source Diffable | Margin Notes | Auto Table Flow | PDF/UA-2 Gate | Verdict |
|:---------|:----------------|:-------------|:----------------|:--------------|:--------|
| Word / Docs GUI | No | Manual boxes | Fragile | Manual | [✗ Fragile]{.verdict-fail} |
| Raw LaTeX | Yes | Complex macros | Manual | Opt-in | [Caveat: high friction]{.caveat} |
| HTML-to-PDF browser | Partial | CSS hacks | Orphaned headers | Weak | [✗ Unreliable]{.verdict-fail} |
| Next Chapter | Yes | Native `.aside` | Repeated headers | Built-in QA | [✓ Promoted]{.verdict-pass} |

: Comparison of four technical publishing workflows across maintainability and layout quality. {#tbl-workflows width="full"}

## Automated Typography as a Build Gate {#automated-qa desc="Catch broken pages, missing fonts, and stranded headings before readers do."}

[A PDF that compiles without LaTeX errors can still ship a stranded heading, a clipped table row, or a substituted system font.]{.aside} Compiling a document is only half of publishing. Visual regressions hide easily in thirty-page reports: an orphan heading sitting alone at the bottom of page twelve, a continued table missing its repeated header row, or a diagram whose text silently fell back to an unembedded font.

::: {.story-sequence}

1. **Lint the AST first.** Catch missing front matter, broken internal links, stray body H1s, and unsupported glyphs before LaTeX even starts.
2. **Enforce design tokens.** Generate LaTeX colors, HTML preview CSS, and diagram palettes from one JSON specification checked for WCAG contrast and color-vision separation.
3. **Verify the rendered pages.** Inspect the output PDF for embedded fonts, overfull boxes, near-blank pages, heading-to-body companionship, and intact table continuation headers.

:::

::: {.callout .verdict-fail title="What fails the release gate"}

Any table row taller than a single page, any unembedded or Type 3 font, any overfull box wider than two points, or any broken internal cross-reference halts the build with an actionable line reference.

:::
