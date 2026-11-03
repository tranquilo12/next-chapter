---
title: "Next Chapter Table Flow Regression"
subtitle: "TOC uniqueness, landscape ownership, and post-table spacing"
date: "Last updated 21 August 2026"
footer: "Next Chapter Table Flow Regression"
paper: letter
---

## Landscape section ownership {#landscape-ownership desc="One part line, one section entry, and one continuous landscape evidence unit." part="Part I — Landscape flow"}

This short section introduction must travel with the subsection and table rather
than being stranded on a portrait page.

### Evidence and interpretation

This short subsection introduction belongs above the wide table.

| Workstream | Q1 | Q2 | Q3 | Q4 | Owner | Status |
|:-----------|---:|---:|---:|---:|:------|:-------|
| Revenue | 100 | 120 | 140 | 160 | Finance | On plan |
| Cost | 60 | 62 | 70 | 80 | Operations | Rising |
| Margin | 40 | 58 | 70 | 80 | Finance | Improving |

: Landscape flow sentinel. The section, introductions, table, and interpretation must share the rotated evidence unit. {#tbl-flow-sentinel layout="landscape" variant="operational"}

LANDSCAPE-TAIL-ONE: This interpretation must remain on the landscape page with
the evidence it explains.

LANDSCAPE-TAIL-TWO: This second contiguous paragraph must also remain there; the
next section heading is the semantic boundary.

## Inline table spacing {#inline-spacing desc="A minimum visual gap separates an upright table from the prose that follows." part="Part II — Upright flow"}

| Gate | Meaning | Evidence |
|------|---------|----------|
| G1 | Renderer completed | PDF exists |
| G2 | Spacing survived | Marker is visibly separated |

: Upright spacing sentinel. {#tbl-spacing-sentinel width="text"}

INLINE-AFTER-MARKER: This paragraph must have a deliberate minimum gap above it;
its first line must never hug the table's bottom rule.

## Evidence link resolution {#evidence-link-resolution desc="Bracketed evidence codes resolve independently to stable entries in the same PDF." part="Part III — Link semantics"}

Each code in this bracket is independently clickable:
[[EV1-E01](#evidence-ev1-e01); [EV1-C01](#evidence-ev1-c01)].

### Evidence guide

#### EV1-E01 — External record {#evidence-ev1-e01}

**Supports:** Native internal-link generation. **Limits:** Fixture-only record.

#### EV1-C01 — Calculation record {#evidence-ev1-c01}

**Supports:** A second target in one bracket cluster. **Limits:** Fixture-only
record.
