---
title: "Riso Polish Regression"
subtitle: "Check marks, verdicts, captioned full-width tables and deep headings in the riso palette."
eyebrow: "Polish regression fixture"
author: "Next Chapter test suite"
date: "11 December 2026"
footer: "Riso polish fixture"
palette: riso
contents: false
tables: flow
paper: letter
---

## Marks and verdicts {#marks desc="Check and cross marks keep their Unicode text and one line."}

The first gate gives [✓ Promoted]{.verdict-pass} and the second gate gives [✗ No cut left]{.verdict-fail}. A bare ✓ and a bare ✗ in running text also keep their Unicode characters. The heavy forms ✔ and ✘ map to the same two marks.

- [x] A finished task shows a checked box.
- [ ] An open task shows an empty box.

## Captioned full-width tables {#tables desc="Short tables stay in one piece with the caption above them."}

Each table below has a caption that spans the full 507.6 point measure and stays on the page of its first row.

| Idea | Verdict | Decode | Verify | Share |
|:-----|:--------|-------:|-------:|------:|
| Draft shortlist | ✓ Promoted | 112.9 | 11.3 | 4.0 |
| Wide verify | ✗ No cut left | 100.5 | 8.2 | 3.1 |
| Early exit | ✗ No cut left | 101.2 | 8.4 | 2.9 |
| Cache reuse | ✓ Promoted | 109.7 | 10.1 | 3.8 |
| Tree depth | ✗ No cut left | 99.3 | 8.0 | 2.2 |
| Prefix hash | ✓ Promoted | 108.4 | 9.9 | 3.6 |
| Block skip | ✗ No cut left | 98.8 | 7.9 | 2.0 |

: Seven experiments and their verdicts. This caption is longer than the 363.6 point text column, so it shows that a caption spans the full 507.6 point measure. {#tbl-seven width="full"}

| Gate | Source | Threshold | Result |
|:-----|:-------|----------:|-------:|
| G1 | Bench A | 100.0 | 112.9 |
| G2 | Bench B | 8.0 | 11.3 |
| G3 | Bench C | 3.0 | 4.0 |
| G4 | Bench D | 9.0 | 10.1 |
| G5 | Bench E | 2.5 | 2.9 |
| G6 | Bench F | 7.5 | 8.4 |
| G7 | Bench G | 95.0 | 99.3 |
| G8 | Bench H | 2.0 | 2.2 |

: Eight gates and their thresholds. {#tbl-eight width="full"}

| Step | Owner | Window | Evidence | Verdict | Note |
|:-----|:------|:-------|:---------|:--------|:-----|
| 01 | Draft | Monday | Run log A | ✓ Promoted | The shortlist keeps its place. |
| 02 | Verify | Tuesday | Run log B | ✗ No cut left | The depth sweep finds no cut. |
| 03 | Cache | Wednesday | Run log C | ✓ Promoted | The reuse rate holds at 61 percent. |
| 04 | Tree | Thursday | Run log D | ✗ No cut left | The extra branch costs more than it saves. |
| 05 | Hash | Friday | Run log E | ✓ Promoted | Prefix hits rise on long prompts. |
| 06 | Skip | Saturday | Run log F | ✗ No cut left | The block skip changes the tie order. |
| 07 | Exit | Sunday | Run log G | ✗ No cut left | The early exit cuts accepted tokens. |
| 08 | Merge | Monday | Run log H | ✓ Promoted | The merge keeps every earlier gain. |
| 09 | Audit | Tuesday | Run log I | ✓ Promoted | The tie audit finds one unit in the last place. |
| 10 | Close | Wednesday | Run log J | ✓ Promoted | The report records the full result. |
| 11 | Hand off | Thursday | Run log K | ✓ Promoted | The next session starts from the report. |
| 12 | Review | Friday | Run log L | ✓ Promoted | The review finds no open item. |

: Twelve steps with a long run. This table is taller than ten rows, so it may break across pages, and its caption in the first head spans the full 507.6 point measure too. {#tbl-twelve width="full"}

| Item | Count |
|:-----|------:|
| Alpha | 3 |
| Beta | 5 |
| Gamma | 8 |

: A small table at the text width. {#tbl-small width="text"}

## Deep headings {#deep desc="Third and fourth level headings keep their first lines."}

### A subsection {#deep-sub}

The subsection text comes first. It gives the heading below it something to follow.

#### A fourth level heading {#deep-four}

The fourth level heading keeps at least three lines of its text with it. A second sentence gives the paragraph a few more lines, so that the heading never sits alone at the foot of a page.
