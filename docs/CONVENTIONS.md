# Authoring conventions

The `next-chapter` styling is driven entirely by markdown structure — there is no per-document configuration beyond the YAML front matter. Follow the conventions below and any document renders with the full design system. The fastest start is to copy `templates/starter.md`.

## Front matter

A YAML block at the very top of the file supplies the title page and footer:

````
---
title: "Document Title Here"        # required — shown large on the title page
subtitle: "An optional subtitle"    # optional — italic serif under the title
eyebrow: "Research Report"          # optional — small-caps label above the title
date: "Last updated 5 July 2026"    # optional — shown at the bottom of the title page
author: "Author Name"              # optional — bold, above the date
footer: "Custom footer text"        # optional — defaults to the title
organization: "Org Name"           # optional — below subtitle, muted sans
docnumber: "DOC-2026-001"          # optional — upper-right of title page
confidential: "Confidential"       # optional — upper-right tracked label
contact: "contact@example.com"     # optional — bottom of title page, muted
palette: "default"                 # optional — "default" (warm) or "conservative" (muted blue/slate)
---
````

`title` and `date` are read directly by the LaTeX header. All other keys are pulled from the front matter by `build-pdf.sh` and injected, so keep them to plain text (avoid raw backslashes and braces). The `eyebrow` renders as a small-caps label in paprika above the accent rule on the title page — use it for document type (e.g. "Research Report", "Technical Brief", "Decision Memo").

The `organization`, `docnumber`, `confidential`, and `contact` keys are optional consulting-grade metadata. `docnumber` and `confidential` appear in the upper-right of the title page; `organization` appears below the subtitle; `contact` appears at the very bottom. Documents without these keys render exactly as before.

The `palette` key selects the colour scheme: `default` (warm paprika/saffron) or `conservative` (muted blue/slate for neutral-brand clients). Omitting it defaults to `default`.

## Sections and headings

| Markdown | Renders as |
|----------|------------|
| `## N. Title` | A **numbered section** with a paprika number chip and saffron rule. The manual `N.` is stripped and the number auto-supplied, so it only has to be present, not correct. Sections are the only level shown in the table of contents. |
| `### Title` | An **unnumbered subsection** with a saffron tick. |
| `#### Title` | A **sub-subsection** (smaller paprika heading). |

There is no H1 in the body — the document title comes from the front matter.

## Stories (optional structured blocks)

For roadmap-style work items, use this exact shape so the labels and gate box style consistently:

````
### Story S3.1 - Do the thing

**Tasks**

- [ ] First task.

**Acceptance criteria**

- [ ] What must be true to call it done.

**Gate**

```bash
uv run pytest tests/test_thing.py
```
````

`**Tasks**` and `**Acceptance criteria**` become styled uppercase labels. `**Gate**` followed by a shell code block becomes a labelled "GATE" command box.

## Callout panel

A tinted "at a glance" panel:

````
::: {.callout title="At a glance"}
**Scope.** One or two short paragraphs.
:::
````

The `title=` is optional (defaults to "At a glance").

## Margin notes (Tufte asides)

Put an aside at the **start of a prose paragraph**:

````
`\aside{Short note that sits in the right margin.}`{=latex}The paragraph text continues here.
````

Only use asides next to plain prose — not beside a table or a diagram, or they collide with the full-width content bleeding into the margin.
For diagrams/tables, use the toolkit-owned `note=` metadata described below instead of a raw `\aside{...}`.

## Diagrams (Mermaid)

Fence a Mermaid diagram, set a layout attribute, and optionally attach explicit figure metadata:

````
```{.mermaid layout=landscape title="System picture" note="Optional short margin note."}
%%{init: {"themeVariables": {"fontSize": "24px"}, "flowchart": {"padding": 18}}}%%
flowchart LR
    A["Start"] --> B["End"]
```

::: {.figure-meta}
This explanation is explicit. The filter renders it below the figure; ordinary
paragraphs after a diagram are left alone as normal prose.
:::
````

- `layout=landscape` — the diagram gets its own true landscape page. Best for **wide** left-to-right diagrams.
- `layout=portrait` (default) — flows inline, width-filled. Best for **tall** top-to-bottom diagrams.
- `reflow=lr` is optional and **opt-in**. Use it only for a simple `flowchart TD/TB` that you explicitly want compacted to left-to-right in portrait layout.
- `title=` and `note=` on the Mermaid fence are optional. `title=` renders a short label above the diagram; `note=` reserves the right-margin note area above portrait diagrams instead of colliding with the full-width content, and becomes a short inline note on dedicated landscape pages.
- A `::: {.figure-meta}` block **immediately after** a diagram or table becomes the explicit explanation below it. The div may also carry `title=` / `note=` attributes if you prefer to keep all figure metadata in one place.
- The optional `%%{init}%%` first line is the per-diagram **font/box-size dial**. The toolkit preserves it as written; if a portrait diagram has no `%%{init}%%`, the filter injects a default portrait-tuned one. Because diagrams are scaled to fill their box, the levers that actually enlarge on-page text are box choice (landscape vs portrait) and a higher text-to-whitespace ratio (bigger `fontSize` with the same or tighter `rankSpacing`/`nodeSpacing`).

Rendering Mermaid needs `mmdc` with headless Chromium, so build on a machine that has it (not a headless sandbox).

## Tables

Plain pipe or grid tables. Small lookup tables stay at text width; denser tables expand to the full Tufte span. Use `width="text"` or `width="full"` on a following `::: {.figure-meta}` block if you need to override the automatic choice. The same metadata block can also carry an explicit title/note/explanation.

## Symbols, currency, and emoji

- **Currency `$`** renders literally (e.g. `$20`, `$1.88`). Dollar-math is disabled, so you don't need to escape currency amounts.
- **Math/rating symbols render** and are safe anywhere, including inside table cells: `≥ ≤ ≠ ≈ × ÷ ± · → ← ↔ … ★ ☆ ✓ ✗`. These are mapped to always-available glyphs, so they survive even if the preferred fonts aren't installed.
- **Pictographic emoji are not rendered** (🚀, ☕, 🎉, ✅, ❌ and friends). Use words or the supported marks above instead — e.g. `✓`/`✗` rather than `✅`/`❌`, or plain "Yes"/"No". (`✅`/`❌` are mapped to `✓`/`✗` as a fallback, but prefer the plain marks.)
- **Strikethrough** (`~~text~~`), **superscript** (`^x^`) and **subscript** (`~x~`) work, including inside tables.

## Horizontal rules

`---` lines between blocks are treated as visual separators in the source and dropped from the output; use them freely to keep the markdown readable.
