---
title: "Inkling-2-Mini and FR-Spec: Finding the Ceiling on Metal"
subtitle: "Experiments 12–15: three speed-up ideas that did not pay off on an M3 Max, and the FR-Spec draft shortlist that did."
eyebrow: "Full-row typography fixture"
author: "Next Chapter test suite"
date: "11 December 2026"
footer: "Riso full-width fixture"
palette: riso
contents: false
---

## A long section heading that runs well past the text column into the margin {#wide-heading desc="A section heading that needs the full row."}

[A margin note directly under a full-row section heading.]{.aside} The heading above uses the full row of 507.6 points. The body text stays in the 363.6 point text column, so the margin note and the heading never share a line. The paragraph is long enough to show the column edge across several lines of running prose in the Newsreader text face.

### A subsection heading stays at the text measure {#sub-heading}

[A margin note directly under a subsection heading.]{.aside} The subsection heading keeps the text measure and the sans-serif face. A second sentence keeps the paragraph on more than one line so that the aside has room beside it.

### A second subsection heading with a shorter title {#sub-two}

The second subsection follows without a margin note. It checks that two headings of the same level keep the same left edge and the same measure.

## Semantic ink classes {#semantic desc="The six semantic span classes."}

Throughput [gained 12.4 percent]{.gain} on the long prompts, while latency [lost 3.1 percent]{.loss} on the short ones. [Caveat: the sample holds only 24 prompts.]{.caveat} The first gate gives [verdict: pass]{.verdict-pass} and the second gate gives [verdict: fail]{.verdict-fail}. [Label.]{.label} A label leads a short list item. The minus sign in [−3.1]{.loss} is the real U+2212 mark. See [the project page](https://example.org/next-chapter) for the link cue, and run `next-chapter-build` on commit `a1b2c3d` at port `:18129` with release `1.2.3`.

| Metric | Before | After | Change |
|:-------|-------:|------:|-------:|
| Decode rate | 100.5 | 112.9 | 12.4 |
| Verify cost | 8.2 | 11.3 | [−3.1]{.loss} |
| Idle share | 4.0 | [3.1]{.loss} | 0.9 |

: Semantic classes in a numeric table. {#tbl-semantic width="text" numeric="2,3,4"}

[A margin note beside the last paragraph of a section. It ends before the next heading starts.]{.aside} This last paragraph of the section is long enough to be taller than its margin note. The next heading uses the full row, so the note must end above it. A paragraph of five lines keeps the note clear of the heading rule and its text, even though the heading now reaches into the margin column.

## A default callout directly under a section heading {#callout-default desc="The default callout tone."}

::: {.callout title="Default tone"}

The default callout keeps the primary ink on its rule. It sits directly under the section heading.

:::

## A failed verdict directly under a section heading {#callout-fail desc="The verdict-fail callout tone."}

::: {.callout .verdict-fail title="Verdict: fail"}

The verdict-fail callout uses the fail ink on its rule. It sits directly under the section heading.

:::

## A caveat directly under a section heading {#callout-caveat desc="The caveat callout tone."}

::: {.callout .caveat title="Caveat"}

The caveat callout uses the muted ink on its rule. It sits directly under the section heading.

:::
