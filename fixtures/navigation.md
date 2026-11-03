---
title: "Next Chapter Navigation Regression"
subtitle: "Chapter strip, kept callouts and table flow"
date: "Last updated 3 November 2026"
footer: "Next Chapter Navigation Regression"
paper: a4
navigation: chapters
tables: flow
---

::: {.callout title="At a glance"}

Every body page carries a strip in its header that lists the four chapters and
marks the current one. The short callout in chapter 2 stays on one page, and the
table in chapter 3 breaks across pages instead of leaving a gap. Jump to the
[short callout](#nav-short-box) to test its link target.

:::

## Where the reader starts {#nav-start nav="Start" desc="The first chapter; its pages mark Start in the strip."}

The strip in the header names each chapter by its `nav` attribute. This chapter
is "Start", so every page of this chapter marks "Start".

NAV-SENTINEL-START: this paragraph is on the first page of the first chapter.

::: {.pagebreak}
:::

## Callouts that keep their title {#nav-callouts nav="Callouts" desc="A short callout stays whole; a long one may break."}

A short callout must never split, so that its title cannot be left alone at the
foot of a page.

::: {.callout #nav-short-box title="R-01 · Probable · A short recommendation box"}

- **Recommendation:** Keep this box on one page.
- **Why:** A title alone at the foot of a page breaks the reader's thread.
- **Decision:** none.

:::

::: {.callout title="A long callout"}

This callout is long enough to break across pages, so it starts only when a few
lines are free. NAV-SENTINEL-LONG-CALLOUT.

The quick reader skims headings and boxes. The careful reader reads every line
of a box, and then checks its evidence. A box that breaks at a sensible point
serves both readers, because each part still begins with a full line of text.

The quick reader skims headings and boxes. The careful reader reads every line
of a box, and then checks its evidence. A box that breaks at a sensible point
serves both readers, because each part still begins with a full line of text.

The quick reader skims headings and boxes. The careful reader reads every line
of a box, and then checks its evidence. A box that breaks at a sensible point
serves both readers, because each part still begins with a full line of text.

The quick reader skims headings and boxes. The careful reader reads every line
of a box, and then checks its evidence. A box that breaks at a sensible point
serves both readers, because each part still begins with a full line of text.

The quick reader skims headings and boxes. The careful reader reads every line
of a box, and then checks its evidence. A box that breaks at a sensible point
serves both readers, because each part still begins with a full line of text.

:::

::: {.pagebreak}
:::

## Tables that flow {#nav-tables nav="Tables" desc="A mid-size table breaks across pages with its header repeated."}

Under `tables: flow`, a mid-size table starts on the current page and continues
on the next one, with its header row repeated, instead of moving whole and
leaving the current page half empty.

Filler prose pushes the table down the page. Filler prose pushes the table down
the page. Filler prose pushes the table down the page. Filler prose pushes the
table down the page. Filler prose pushes the table down the page.

Filler prose pushes the table down the page. Filler prose pushes the table down
the page. Filler prose pushes the table down the page. Filler prose pushes the
table down the page. Filler prose pushes the table down the page.

Filler prose pushes the table down the page. Filler prose pushes the table down
the page. Filler prose pushes the table down the page. Filler prose pushes the
table down the page. Filler prose pushes the table down the page.

| Period | Work | Starts only when | Hours |
| --- | --- | --- | --- |
| Week 1 | Set up the record page and send the profile request | Nothing | 4–8 |
| Week 2 | Write the first report in your own prose | The profile request is sent | 20–30 |
| Week 3 | Decide whether to write the workshop paper | The report is submitted | 1 |
| Week 4 | Write the workshop paper, capped at thirty hours | The decision note says go | 20–30 |
| Week 5 | Publish the write-up on the record page | The paper is submitted or skipped | 10–15 |
| Week 6 | Register for the workshop, or withdraw the paper | The workshop decision has arrived | 1 |
| Week 7 | Build the smallest sandbox and reproduce one statistic | The write-up is public | 10–15 |
| Week 8 | Write the go or no-go note for the sandbox study | The statistic is reproduced | 2 |
| Week 9 | Pre-register the sandbox study with its stop rule | The note says go | 4–6 |
| Week 10 | Run the sandbox study and keep the run log | The pre-registration is time-stamped | 30–60 |
| Week 11 | Check each claim against the registered metric | The runs are complete | 8–12 |
| Week 12 | Send the draft to two named outside readers | Each claim has a figure and a script | 4–6 |
| Week 13 | Answer every reader comment as fixed or declined | Both readers have replied | 6–10 |
| Week 14 | Submit the workshop paper and publish the preprint | Every checklist line has an answer | 3–5 |

: Flow sentinel. A mid-size table that starts low on a page. {#tbl-nav-flow}

NAV-SENTINEL-AFTER-TABLE: this paragraph follows the flowing table.

::: {.pagebreak}
:::

## Where the reader ends {#nav-end nav="End" desc="The last chapter; its pages mark End in the strip."}

This chapter is "End". Its pages mark "End" in the strip, and the link in the
first callout leads back to the [short recommendation box](#nav-short-box).

NAV-SENTINEL-END: this paragraph is on the first page of the last chapter.
