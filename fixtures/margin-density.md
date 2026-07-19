---
title: "Next Chapter Margin Density Fixture"
subtitle: "Adjacent notes, notes beside headings, footnotes, and collisions"
date: "Last updated 19 July 2026"
footer: "Next Chapter Margin QA"
---

This fixture stresses the one-sided margin system: adjacent asides that could
collide, notes next to headings, footnotes competing with margin notes, a margin
figure, an over-long note that must degrade inline, and long URLs inside notes.
The margin gate: no note overlaps another, no note runs off the page, and no
content is lost. Build at both papers (`--paper both`).

## Adjacent notes {#adjacent}

[First note: this sits in the margin beside the opening lines.]{.aside} This
paragraph opens the section and carries the first margin note. The text runs on
for a few lines so the note has room beside it before the next paragraph begins
its own note just below, which is where two notes are most likely to touch.

[Second note: immediately below the first, testing the minimum gap.]{.aside} The
second paragraph follows closely and places its own note. With `\marginparpush`
set to a minimum gap, these two notes must stack without overlapping — the second
is pushed down if the first is still occupying its slot.

[Third note: a run of three notes in quick succession.]{.aside} A third
paragraph, a third note. Three notes in a row is the realistic worst case for a
dense margin column; each must remain legible and separate from its neighbours.

## Notes beside a heading {#beside-heading}

[A note placed right at a section boundary, beside the heading above.]{.aside}
This paragraph immediately follows a heading and puts a note in the margin next
to the heading region. The note must not ride up over the heading rule or collide
with any note from the previous section.

### A subsection with an adjacent note

[A note beside a subsection heading.]{.aside} A note next to a lower-level
heading tests the same boundary behaviour one level down, where the vertical
spacing before the heading is smaller.

## Footnotes competing with notes {#footnotes}

[A margin note on the same lines as a footnote reference.]{.aside} This paragraph
carries both a margin note and a footnote reference[^one] on nearby lines. The
margin note lives in the right margin; the footnote lives at the page foot. They
occupy different regions and must not interfere.[^two]

[^one]: The first footnote. It sits at the bottom of the page, independent of the margin column.
[^two]: A second footnote to add pressure at the page foot while notes sit in the margin.

## A margin figure {#margin-figure}

[A text note just above a margin figure, testing note-then-figure stacking.]{.aside}
This paragraph precedes a margin figure. A margin note followed by a margin figure
must stack in the margin column without the two overlapping.

## Over-long note degrades inline {#over-long}

[This note is deliberately written well past the two-hundred-and-eighty character margin-note limit so that the build recognises it as too long to sit safely in the margin, warns about it, and sets it inline as a small muted parenthetical instead — which guarantees it cannot overlap any neighbouring margin note no matter how crowded the column becomes.]{.aside} This paragraph carries an
over-long note that must degrade to an inline aside rather than a margin note.

## Long URLs in notes {#long-urls}

[See the full endpoint at <https://api.example.com/v2/organizations/9f3/resources?expand=all&limit=100>.]{.aside}
This paragraph's note contains a long URL that must break within the narrow
margin column rather than overflowing off the page edge.

::: {.pagebreak}
:::

## After a page break {#after-break}

[A note on the first paragraph after a forced page break.]{.aside} This section
begins on a fresh page after an explicit `.pagebreak`. Its note must render
cleanly at the top of the new page, unaffected by the notes on the previous page.
