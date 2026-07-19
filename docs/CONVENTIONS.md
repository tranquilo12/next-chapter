# Authoring conventions

The `next-chapter` styling is driven entirely by markdown structure — there is no per-document configuration beyond the YAML front matter. Follow the conventions below and any document renders with the full design system. The fastest start is to copy `templates/starter.md`.

Authors write **meaning, not layout**: semantic spans and fenced divs (`.aside`, `.story-sequence`, `.gate`), native Pandoc figures and tables, and native internal links. The toolkit turns those into the designed PDF, and into an HTML preview. Run `uv run next-chapter-lint <doc.md>` to check a document against the dialect before building.

## Front matter

A YAML block at the very top of the file supplies the title page and footer:

````yaml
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

The linter validates enum-valued keys and rejects unknown values: `palette` ∈ {default, conservative}, `paper` ∈ {a4, letter}. `lint-allow: [rule, ...]` waives named linter rules for a single file (used only by fixtures with deliberate violations).

## Sections and headings

| Markdown | Renders as |
|----------|------------|
| `## Title {#id}` | A **numbered section** with a paprika number chip and saffron rule. Numbering is supplied automatically — never write a manual `N.`. Give each section a stable `{#id}` so links and reorders are safe. Sections are the only level shown in the table of contents. |
| `### Title` | An **unnumbered subsection** with a saffron tick. |
| `#### Title` | A **sub-subsection** (smaller paprika heading). |

There is no H1 in the body — the document title comes from the front matter. The linter rejects body H1s, heading-level jumps (e.g. `##` then `####`), and obsolete manual `N.` numbers.

A heading's optional attributes:

- `{#id}` — the cross-reference target. Link to it with a native `[text](#id)`.
- `desc="…"` — a one-line summary shown under the section in the annotated contents.
- `part="…"` — draws a Part divider above the section in the contents list **and starts the section on a fresh page** (a part is a designed opener).

**Page flow.** Sections flow continuously — a section no longer forces a page break just because it is numbered; the heading reserves enough space to stay with the text that follows it. To force a break explicitly, use the page-break escape hatch:

```markdown
::: {.pagebreak}
:::
```

This is the only way to force a `\clearpage`; use it sparingly, for genuine designed breaks.

## Native internal links

Link between sections, figures, and tables with ordinary Markdown links to an `#id`:

````markdown
See the [decision packet](#decision-packet) and [Figure 3](#fig-graph).
````

These resolve in both PDF and HTML. Do not write raw `\hyperlink`/`\hypertarget` — a native `{#id}` on a heading, figure, or table caption is its own target, and the toolkit emits the anchors for you. The linter reports a link to an id that has no matching target.

## Margin notes (Tufte asides)

Write an aside as a bracketed span at the **start of a prose paragraph**:

````markdown
[Short note that sits in the right margin. Links [like this](#some-id) work.]{.aside} The paragraph text continues here.
````

Only use asides next to plain prose — not beside a table or a diagram, or they collide with the full-width content bleeding into the margin. For diagrams/tables, use the toolkit-owned `note=` metadata described below instead.

**Keep asides short.** A note is a brief remark beside the text, not a second column of prose, and it must not carry essential content that appears nowhere else. A note longer than ~280 characters risks overlapping the next note, so the build warns and sets that note **inline** (a small muted parenthetical) instead — nothing ever overlaps silently. If you see that warning, shorten the note or move the content into the body.

> **Deprecated:** the old raw `` `\aside{...}`{=latex} `` pattern still renders but emits a build-time deprecation warning and fails the linter. Use `[…]{.aside}`.

## Stories and gates

For roadmap-style work items, `**Tasks**` and `**Acceptance criteria**` become styled uppercase labels:

````markdown
### Story S3.1 — Do the thing

**Tasks**

- [ ] First task.

**Acceptance criteria**

- [ ] What must be true to call it done.
````

Wrap a gate command in a `.gate` fenced div:

````markdown
::: {.gate}

```bash
uv run pytest tests/test_thing.py
```

:::
````

For a narrative sequence of steps, wrap an **ordered list** in a `.story-sequence` div. Each item's leading **bold phrase** becomes the card title; the rest (including inline links) is the card body:

````markdown
::: {.story-sequence}

1. **Asset signal.** A quay crane shows abnormal vibration. See the [source map](#source-map).
2. **Specification ambiguity.** The part has three descriptions across systems.

:::
````

> **Deprecated:** the old `**Gate**` + code-block pair and the raw `\storystep{…}` macro still render but warn and fail the linter. Use `::: {.gate}` and `::: {.story-sequence}`.

## Callout and lane panels

A tinted "at a glance" panel:

````markdown
::: {.callout title="At a glance"}

**Scope.** One or two short paragraphs.

:::
````

The `title=` is optional (defaults to "At a glance"). A `::: {.lane-block tone="…"}` div renders a coloured source-map lane; `tone` ∈ {commercial, regulatory, execution, logistics, asset, procurement, evidence}.

## Diagrams (Mermaid and assets)

Fence a Mermaid diagram and carry its identity on the fence itself:

````markdown
```{.mermaid #fig-system layout=landscape title="System picture" note="Optional short margin note." caption="An explanation rendered below the figure." alt="A text alternative for accessibility."}
%%{init: {"themeVariables": {"fontSize": "24px"}, "flowchart": {"padding": 18}}}%%
flowchart LR
    A["Start"] --> B["End"]
```
````

For a **pre-rendered asset** (a PDF/SVG under `diagram-assets/`), write a native figure — the bracket text is the caption, `alt=` is the text alternative:

````markdown
![A federated overlay, not a replacement platform.](diagram-assets/main-federated-architecture.pdf){#fig-federated alt="Source systems feed a governed evidence plane." layout="landscape"}
````

- `layout=landscape` — the diagram gets its own true landscape page. Best for **wide** left-to-right diagrams.
- `layout=portrait` (default) — flows inline, width-filled. Best for **tall** top-to-bottom diagrams.
- `reflow=lr` is optional and **opt-in**: only for a simple `flowchart TD/TB` you explicitly want compacted to left-to-right in portrait layout.
- `title=` renders a short label above the diagram; `note=` reserves the right-margin note area (portrait) or a short inline note (landscape); `caption=` (mermaid) / the image bracket text (asset) becomes the explanation below the figure; `alt=` / the bracket text is the accessibility description carried into the HTML preview.
- The optional `%%{init}%%` first line is the per-diagram **font/box-size dial**, preserved as written; if a portrait diagram has none, the filter injects a default portrait-tuned one. Because diagrams fill their box, the levers that enlarge on-page text are box choice (landscape vs portrait) and a higher text-to-whitespace ratio (bigger `fontSize`, tighter spacing).

The linter requires every figure to have a caption and a text alternative.

Rendering Mermaid needs `mmdc` with headless Chromium, so build on a machine that has it (not a headless sandbox).

> **Deprecated:** the `.asset-diagram` fence and the trailing `::: {.figure-meta}` block still render but warn and fail the linter. Use a native figure (or a captioned mermaid fence).

## Tables

Plain pipe or grid tables, with a **native Pandoc caption** carrying the id and width:

````markdown
| Gate | Meaning | Evidence |
|------|---------|----------|
| G1 | Story is done | Story command passes |

: Gate evidence. {#tbl-gates width="text"}
````

Small lookup tables stay at text width; denser tables expand to the full Tufte span automatically. Use `width="text"` or `width="full"` on the caption to override the automatic choice. Give a table an id + caption whenever it is cross-referenced; the linter flags a table that has an id but no caption.

**Visual variant.** Tables render in one of two styles, chosen with `variant=` on the caption:

- `variant="editorial"` *(default)* — booktabs rules, no header fill, dark bold-sans labels, no zebra. Use for reports and evidence.
- `variant="operational"` — restrained header fill + zebra rows. Use for dense status matrices where scan speed matters.

```markdown
: Deployment matrix. {#tbl-deploy width="full" variant="operational"}
```

**Numeric columns.** Declare decimal-aligning columns with `numeric=` — a comma-separated list of 1-based column indices. Those columns align on the decimal point (integers align as integers), sized from the actual values; other columns are unaffected. Use it only for genuinely numeric columns — mixed prose/number columns should stay ordinary right-aligned text (`--:`).

```markdown
| Line item | Qty | Unit price | Amount |
|:----------|----:|-----------:|-------:|
| Quay crane | 2 | 4,120.00 | 8,240.00 |

: Charges. {#tbl-charges numeric="2,3,4"}
```

Decimal alignment uses `siunitx`; where it is unavailable in the build's TeX tree, numeric columns fall back to right-aligned text (no build ever fails over it).

**Wide tables.** By default a table stays in the text measure when it is small, widens to the full Tufte span when denser, and — only if its narrowest column would otherwise become illegibly thin — rotates onto a landscape page (with a build warning). Tables are never shrunk to fit. To pin the behaviour, set `layout=` on the caption:

- `layout="text"` / `layout="full"` — force the text measure or the full span.
- `layout="landscape"` — always rotate onto a dedicated landscape page.
- `layout="transpose"` / `layout="split"` / `layout="appendix"` — accepted intents for very wide tables (currently render as landscape; dedicated handling is staged).

```markdown
: Quarterly plan by workstream. {#tbl-plan layout="landscape"}
```

A table too wide to stay legible even in landscape, with no explicit `layout=`, fails the build with an actionable message — reduce columns, split it, or choose an explicit `layout=`.

> **Deprecated:** setting a table's width/title via a trailing `::: {.figure-meta}` block still works but warns and fails the linter. Put them on the native caption instead.

## Symbols, currency, and emoji

- **Currency `$`** renders literally (e.g. `$20`, `$1.88`). Dollar-math is disabled, so you don't need to escape currency amounts.
- **Math/rating symbols render** and are safe anywhere, including inside table cells: `≥ ≤ ≠ ≈ × ÷ ± · → ← ↔ … ★ ☆ ✓ ✗`. These are mapped to always-available glyphs, so they survive even if the preferred fonts aren't installed.
- **Pictographic emoji are not rendered** (🚀, ☕, 🎉, ✅, ❌ and friends). Use words or the supported marks above instead — e.g. `✓`/`✗` rather than `✅`/`❌`, or plain "Yes"/"No". The linter warns on unsupported glyphs. (`✅`/`❌` are mapped to `✓`/`✗` as a fallback, but prefer the plain marks.)
- **Task-list checkboxes** work: `- [x]` renders as a ruled box with a paprika check (done) and `- [ ]` as an empty ruled box (todo). The raw ballot glyphs `☐ ☑ ☒` map to the same marks, so a checklist reads cleanly rather than as the font's default boxed-times.
- **Strikethrough** (`~~text~~`), **superscript** (`^x^`) and **subscript** (`~x~`) work, including inside tables.

## Horizontal rules

`---` lines between blocks are treated as visual separators in the source and dropped from the output; use them freely to keep the markdown readable.

## Build, lint, and preview

````bash
uv run next-chapter-build <input.md> [output.pdf] [asset-dir]   # the PDF (primary artifact)
uv run next-chapter-lint  <input.md> [more.md ...]              # check the dialect
uv run next-chapter-html  [--check] <input.md> [output.html]    # the HTML preview
uv run next-chapter-qa    [--profile digital] [doc.md ...]      # build + gate + render PNGs
````

The PDF is the primary deliverable; the HTML preview is a supported secondary artifact that carries the same content, styled more simply. `--profile digital` requires the preferred Libertinus fonts to be genuinely embedded (see `README.md`).

## Build profiles

`--profile` selects how a document is rendered. All four take the same Markdown; the profile only changes the engine, fonts, and preamble.

| Profile | Engine | Purpose |
|:--------|:-------|:--------|
| `compatibility` | tectonic | Minimal local build; TeX Gyre fonts accepted (default). |
| `digital` | xelatex | Client build; Libertinus embedded, full design system. |
| `print` | xelatex | Client-ready print; restrained colour, black links. |
| `accessible` | **lualatex** | Tagged **PDF/UA-2** pilot (opt-in; see below). |

### The accessible profile (tagged PDF/UA-2)

`--profile accessible` produces a tagged, PDF/UA-2 document with a structure tree, XMP metadata, figure text alternatives, and reading-order-safe layout — for readers who use assistive technology. It is **additive and opt-in**: it does not change the other profiles or the default build.

- **Engine:** LuaLaTeX only (LaTeX PDF tagging is LuaLaTeX-only). Requires `lualatex` plus `lualatex-math` (`sudo tlmgr install lualatex-math`).
- **What changes vs. digital:** margin notes (`.aside`) render **inline** as parentheticals rather than in the margin (out-of-flow notes break reading order); callouts/story-steps/lanes become titled paragraph blocks; wide tables/diagrams stay upright and full-measure (no landscape rotation); tables force the editorial variant; flattened diagrams are marked as decorative artifacts and their `alt=` text is emitted as real, readable text. Keep authoring the document exactly as normal — the profile handles the accessible rendering.
- **Always provide `alt=`** on figures/diagrams — it becomes the screen-reader text alternative.
- **Validate** with veraPDF: `uv run next-chapter-qa --profile accessible <doc.md>` runs the PDF/UA-2 gate (requires `verapdf` on `PATH`: `brew install verapdf`). `fixtures/tagging.md` is the reference fixture.
- **Status:** a validated pilot. It is not promoted to the default until its long-report pagination and visual quality match the digital profile.
