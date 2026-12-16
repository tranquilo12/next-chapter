---
title: "Field Notes on Quiet Typography"
subtitle: "Warm book stock, botanical plates, and editorial restraint in long-form documents"
eyebrow: "Monograph Specimen"
date: "December 2026"
author: "Next Chapter Press"
footer: "Field Notes on Quiet Typography"
palette: ledger-leaf
art: full
cover-plate: cardamom
sprig: "on"
paper: letter
tables: flow
contentsintro: "A demonstration of the Ledger & Leaf palette: clean book typography, deep burgundy and ochre inks, deterministic botanical vector plates, and quiet margin proportion."
---

## Proportion Before Ornament {#proportion desc="Establish page rhythm and reading calm before introducing botanical marks." part="Part I — Page Craft" plant="pepper"}

::: {.part-intro}

Warm book proportion, measured margins, and deterministic botanical plates rendered from vector geometry.

:::

[In Ledger & Leaf, ornament is deterministic and space-aware: marks appear only where measured margins have room to breathe.]{.aside} Good book design whispers rather than shouts. Before placing a single rule, plate, or sprig, the page must carry an effortless reading rhythm: comfortable line length, generous vertical breathing room around headings, and crisp typographic contrast between running prose and structural metadata.

The `ledger-leaf` palette pairs crisp book stock with deep burgundy display typography, ochre accent rules, and deterministic botanical illustrations — cover plates, part openers, running sprigs, and closing tailpieces — procedurally generated as vector geometry in `pandoc/art/` so prints remain razor-sharp at any magnification.

::: {.callout title="When to choose Ledger & Leaf"}

Use `palette: ledger-leaf` with `art: full` for annual monographs, field reports, essays, and long-form strategy publications meant to feel like printed editions rather than slide printouts. Set `art: marks` for understated dividers, or `art: none` for pure typography on warm paper stock.

:::

## The Lifecycle of a Print Edition {#lifecycle desc="Follow a manuscript from plain Markdown through typographic auditing to archival output." part="Part II — Production" plant="saffron"}

::: {.part-intro}

Every edition progresses from plain Markdown through automated typography and flow gates before reaching readers.

:::

A finished monograph moves through five discrete publication states. Each transition is enforced by code rather than manual eyeball checks alone.

![Every manuscript advances through deterministic validation gates from draft source to published edition.](../../fixtures/diagram-assets/document-states.pdf){#fig-states alt="Vertical lifecycle diagram from Draft Source to AST Clean, Typeset Artifact, QA Verified, and Published Edition, with a revision loop on gate failure." layout="portrait" maxh="0.68"}

### Botanical art controls

Front matter exposes three deterministic artwork levels without altering a single paragraph of prose:

| Front-Matter Setting | Cover Plate | Part Openers | Section Sprigs & Tailpieces | Ideal Context |
|:---------------------|:------------|:-------------|:----------------------------|:--------------|
| `art: full` | Yes | Yes | Space-checked placement | Flagship monographs & books |
| `art: marks` | Minimal mark | Typographic | Section marks only | Clean editorial essays |
| `art: none` | Typographic | Typographic | None | Dense technical specifications |

: Ledger & Leaf artwork controls configured through a single front-matter key. {#tbl-art-modes width="full"}

### Closing checklist for print delivery

::: {.story-sequence}

1. **Inspect warm stock contrast.** Verify that body ink, muted captions, and link rules maintain clear separation both on screen and under `--profile print`.
2. **Verify art-free layout stability.** Confirm that toggling `art: full` versus `art: none` preserves pagination and never displaces prose lines.
3. **Archive both formats.** Ship the typeset PDF as the primary reading artifact alongside the checked HTML5 preview for quick browser reference.

:::
