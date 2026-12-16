---
title: "Figure Lead Fixture"
footer: "Figure Lead Fixture"
contents: false
---

## Short introduction before a wide figure {#wide-first desc="A section that opens the document."}

[A margin note that must set in the text on a rotated page.]{.aside} The next figure gives the result.

![Figure result for the wide figure.](diagram-assets/pipeline-architecture.pdf){#fig-wide-first alt="The Next Chapter publishing pipeline." layout="landscape"}

## Second section {#second desc="Prose between two figures."}

This section has prose so the next heading does not start a page. See the [wide figure](#fig-wide-first), the [next section](#tall-first), and the [tall figure](#fig-tall-first).

::: {.pagebreak}
:::

## Short introduction before a tall figure {#tall-first desc="A section after a deliberate break."}

[A margin note beside the sentence.]{.aside} The next figure gives the result for a tall drawing. It stays on the page with this heading.

![Figure result for the tall figure.](diagram-assets/document-states.pdf){#fig-tall-first alt="The document publication lifecycle." layout="portrait"}

## After the figures {#after-figures desc="Prose after both figures."}

This section confirms that body text continues after the figures.
