---
title: "Broken References and Raw LaTeX Fixture"
---

## Real Section {#real}

This links to a [missing anchor](#does-not-exist) and uses a raw
`\aside{margin note}`{=latex} that should be a `[…]{.aside}` span instead.

There is also a raw `\storystep{1}{T}{B}{}`{=latex} macro in the content.
