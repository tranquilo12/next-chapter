---
title: "Bad Figure and Table Fixture"
---

## Figures and Tables {#ft}

An image with an id but no caption is not a real figure and has no text
alternative:

![](diagram-assets/example.pdf){#fig-x layout="sideways"}

A table with an id but no caption cannot show a title:

| A | B |
|---|---|
| 1 | 2 |

: {#tbl-x}

An unknown Next Chapter class and attribute:

::: {.mystery-box tone="ultraviolet"}
This class is not part of the Next Chapter dialect.
:::
