# Authoring guide for next-chapter reports

This guide specifies the Markdown structures for next-chapter. Use the examples to write the source.
The [external author guide](EXTERNAL-AUTHOR.md) gives the build procedure, tested limits, and checks for delivery.

Use the Markdown structures for callouts, story lists, figures, and tables. The toolkit formats these structures in PDF and HTML. Use front matter and the documented attributes to specify layout.

> **How to use this guide.** §1 is a copy-paste skeleton. §2–§11 are the
> constructs, each with a *correct* example. §13 is the **Lessons learned** list —
> concrete failures we have already hit and the rule that prevents each; read it
> before you write, not after. §14 is a **pre-flight checklist** to run against
> your draft. §12 is how to build and lint.

---

## 1. Quick start — the document skeleton

Copy this, then replace the content. It already obeys every rule.

````markdown
---
title: "Unified Process and Data Architecture for a Port Group"
subtitle: "An optional subtitle"
eyebrow: "Research Report"
date: "Last updated 21 July 2026"
author: "Author Name"
paper: letter
---

::: {.callout title="At a glance"}

**What this is.** One short paragraph orienting the reader — scope, and the
single most important takeaway.

:::

## First Section {#first-section desc="One-line summary shown in the contents."}

Ordinary prose. Sections are numbered automatically — never type the number.

### A subsection

More prose. Subsections are unnumbered.

## Second Section {#second-section desc="Another one-line contents summary."}

Prose, a table, a figure, a callout — whatever the section needs.
````

Build it with `uv run next-chapter-build your-doc.md`. Lint it with
`uv run next-chapter-lint your-doc.md`. Both must pass before you hand it over.

---

## 2. Front matter

A YAML block at the very top supplies the title page and running footer. Only
`title` is strictly required.

````yaml
---
title: "Document Title Here"        # required — large on the title page
subtitle: "An optional subtitle"    # optional — italic serif under the title
eyebrow: "Research Report"          # optional — small-caps label above the title
date: "Last updated 21 July 2026"   # optional — bottom of the title page
author: "Author Name"               # optional — bold, above the date
footer: "Custom footer text"        # optional — defaults to the title
organization: "Org Name"            # optional — below the subtitle, muted
docnumber: "DOC-2026-001"           # optional — upper-right of title page
confidential: "Confidential"        # optional — upper-right tracked label
contact: "name@example.com"         # optional — very bottom of title page
paper: "letter"                     # optional — "letter" (default) or "a4"
palette: "default"                  # optional — "default" ("nc-default"), "conservative", or "ledger-leaf"
contents: false                     # optional — false hides the generated contents page
navigation: chapters                # optional chapter strip on supported body pages
tables: flow                        # optional — mid-size tables break across pages
---
````

Rules:

- Keep every value **plain text** — no raw backslashes, `{`, or `}`. These
  strings are injected into LaTeX; braces and backslashes will break the build.
- `eyebrow` is the document type ("Research Report", "Technical Brief",
  "Decision Memo"). It renders as a small-caps paprika label.
- `palette` ∈ {`default`, `nc-default`, `conservative`, `ledger-leaf`}. `paper` ∈ {`letter`, `a4`}.
  `navigation` ∈ {`chapters`, `none`}. `tables` ∈ {`flow`, `default`}. The
  linter rejects any other value. `conservative` renders muted slate-blue chrome,
  HTML preview, and Mermaid styling; `ledger-leaf` enables the bundled Libertinus
  editorial typography, Candidate C palette, and optional botanical art keys below.
- `navigation: chapters` adds a strip to supported body pages. The strip marks the current chapter and shows chapter start pages.
  Use `nav=` for a short name, as in `## The record {#record nav="Record" desc="…"}`.
  A landscape table can remove its chapter from the strip. The tagged profile has no running header, so it does not draw the strip.
  Its PDF outline and contents give the same destinations.
  [Navigation test](research/2026-11-pdf-quality/.research/round-1/strand-2-reader-design.md)
- `tables: flow` lets an upright table break when its estimated height exceeds about one third of a page.
  In the `riso` and `saffron` palettes only a tall table breaks: a table of more than ten rows, or one taller than about 45 percent of a page.
  A shorter table stays whole.
  Each continuation page repeats the column labels once. `next-chapter-qa` checks that each page with rows has the labels,
  and that no page prints them twice.
  [Page flow tests](research/2026-11-pdf-quality/.research/pagination/README.md)
- `contents: false` hides the generated contents page, for a document that
  carries its own chapter map.
- Use the documented front-matter keys. A misspelled key can pass lint without a warning.

---

## 3. Sections and headings

### Reader edition

Set `edition: reader` with `palette: riso` or `palette: saffron` for the untagged PDF profiles. The title and generated contents share the first page when space permits. A long contents list continues on the next page. Use `contentsintro` for an optional short deck and `footer` for a short running title. Set `contents: false` to omit the contents. The accessible profile keeps its tagged layout.

### Digital papers for the website

Set `NC_WRITING_STYLE=horizon` or `NC_WRITING_STYLE=index` for a digital paper.
Use `palette: riso` and `contents: false` in the source.
The Horizon style uses a panorama and Instrument Serif.
Use `NC_WRITING_SCENE` to select `sunrise` (default), `ember`, `blue-hour` or `mountain-mist` for Horizon.
The Index style uses Instrument Sans Bold and a small square.
Both styles keep the text column, margin notes and full-width tables.
The setting does not change reader documents, contents pages, other palettes, HTML previews or other PDF profiles.
Omit the variable for the usual layout.

```sh
NC_WRITING_STYLE=horizon ./build-pdf.sh --profile digital paper.md build/horizon.pdf
NC_WRITING_STYLE=index ./build-pdf.sh --profile digital paper.md build/index.pdf
```

The website study `design/audit-2026-12-12/writing-art.mjs` generates the four `horizon-*.jpg` files from the home scenes.
The font file `InstrumentSans-Bold.ttf` uses weight 700 from the website file `InstrumentSans-Variable.woff2`.
The font licences are in `pandoc/fonts/`.

### Full-row headings (riso and saffron)

In the `riso` and `saffron` palettes, the cover title, the cover subtitle, and each `##` section heading use the full row. The row is the text column plus the margin column: 507.6 points on Letter. The body text and each `###` heading keep the text column of 363.6 points.

- A title or heading word never breaks at a hyphen. A name such as `Inkling-2-Mini` or `FR-Spec` stays on one line.
- A `##` heading and its rule reach the right edge of the margin column. A margin note can sit beside the first paragraph under it, but it cannot share the line of the heading.
- A long note at the end of a section can reach the next `##` heading. Keep the last note of a section shorter than the paragraph that holds it.
- A `###` or `####` heading reserves its first lines before it starts. The heading and its link target then stay on one page.

### Tables and marks (riso and saffron)

- A table body uses the sans-serif face, as the column labels do, and no word in a cell breaks at a hyphen. The reader edition keeps its serif table text.
- A full-width table that stays whole holds its caption inside its block, above the rows. The caption then spans the full row of 507.6 points and cannot stay alone at the foot of the page before its table.
  A table that breaks shows the caption once, above the column labels of its first page.
  A text-width table, a caption with a margin note, and the accessible profile keep the caption above the table. A no-break rule ties the caption to the table.
- `✓` and `✗` keep their Unicode characters in the PDF text, so a reader can search and copy them. These two marks use the embedded Noto Sans Symbols 2 face (SIL Open Font License). The other palettes keep the Dingbats glyph.
- `.verdict-pass` and `.verdict-fail` text never wraps onto a second line. Keep a verdict short, such as `✓ Promoted`.
- A figure with an explicit `maxh=` also limits the space that its page reserve holds, so a wide, short figure can follow a table on the same page.
- A landscape page and the tagged `accessible` profile keep the text column. The `default`, `conservative`, and `ledger-leaf` palettes are unchanged.
- The eyebrow, the cover metadata line, the section number, the `###` heading, and the table column labels use the sans-serif face. The text face is serif, and monospace is for literal code (see §9).

### Ledger & Leaf art

Set `palette: ledger-leaf` to select the look. Set `art: full` to show art. Set `art: none` to omit it. The key also accepts `marks`.

Set `cover-plate: cardamom` to select the cover plate. Set `plant="pepper"` or `plant="saffron"` on a Part heading. The Part plate uses that plant. The fallback puts the plate on a dedicated opener page.

Set `sprig: on` to show a section sprig. The default is `sprig: off`, which keeps the fallback until the owner makes a decision. Each level-2 heading in a Part with a plant gets a sprig. The sprig grows from the section rule into the margin column. The rule continues across the gutter as its stem. The sprig uses no space, so `sprig: on` and `sprig: off` give the same words and positions. The three forms of the plant follow in turn. The tagged profile has no section sprig. A heading that a figure or a table takes to its page gets no sprig. Set `sprig="off"` on a heading to remove its sprig.

Set `fill: on` to put art in empty space. The default is `fill: off`. The key needs `palette: ledger-leaf` and `art: full`. Two rules decide where art goes. Rule T puts a vine tailpiece in a large empty space at the foot of a page. The tailpiece shows the plant of the Part, in the size that the space allows. Rule V hangs a margin vine under the aside of a section start that has a moderate empty space. A page gets one fill at the most. A page full of text gets none. The tagged profile paints no fill.

The fill needs a record. Do these steps in this order:

1. Build the PDF and its art-free build. Run `check_art.py` with `--source`. The check measures the space on each page. It writes `report.md.art-fill.json`, which lists each tailpiece by page and each vine by heading id. It also prints one line for each placement and one line for each page that gets no fill.
2. Build again. The build reads the record and paints the fills. A fill moves no word, so the page flow stays the same.
3. Run the check again. It must report no error.

Only a Tectonic build writes the record. XeLaTeX and LuaLaTeX read the record and the check tests their fills. The record holds the SHA-1 of the source and of its removal list. The build compares both values with the files. If one differs, the build paints no fill and prints one warning: `fill record is stale`. A build with no record paints no fill and prints no warning. A build that has a different page count from the record writes a warning in the TeX log. The check reports a changed source, a changed removal list and a changed page count as `fill record is stale`. Run the check on the new build to write the record again. Keep the record with the source. Do not edit the record by hand.

A Part heading can have an introduction in a `::: {.part-intro}` div directly after the heading. Put one paragraph in the div. The Ledger & Leaf opener centres that paragraph, a section list with page numbers, and an in-flow plate on the paper. The list comes from the section headings. The old look omits the introduction div.

The Part caption stays visible when you select `art: none`. This keeps the text positions equal between the two builds.

For a Tectonic build, compare the art PDF with its art-free build:

```sh
NC_ART=none ./build-pdf.sh report.md report-plain.pdf
.venv/bin/python scripts/check_art.py report.pdf report-plain.pdf --source report.md
```

The check writes `report.md.art-removals.json` when a margin plate or a section sprig fails. The next build puts that plate below the title band. The next build also removes each failed sprig. A sprig fails in four conditions. Its ground is not on the section rule. Other ink is within 12 pt. Its page has a full-measure table. An earlier sprig is on its page. The margin stage line has priority over a sprig. QA prints each removal and its rule. Keep the removal file with the source. Do not edit a removal without a new check.

| Markdown | Renders as |
|----------|------------|
| `## Title {#id}` | A **numbered section** — paprika number chip + saffron rule. The only level in the table of contents. |
| `### Title` | An **unnumbered subsection** (saffron tick). |
| `#### Title` | A **sub-subsection** (smaller paprika heading). |

Hard rules (all enforced by the linter):

- **No H1 (`#`) in the body.** The title comes from front matter. `body-h1` fails.
- **Never write a manual number** — not `## 3. Foo`, not `### 3.1 Bar`.
  Numbering is automatic. `manual-number` fails.
- **No heading-level jumps** — `##` may be followed by `###`, never straight to
  `####`. `heading-jump` fails.
- **Give every section a stable `{#id}`** so links survive reordering.

Optional heading attributes:

- `{#id}` — the cross-reference target.
- `desc="…"` — a one-line summary shown under the section in the annotated
  contents. Put it on every `##` section; it is what makes the contents page
  useful.
- `part="…"` — draws a **Part divider** in the contents and **starts the section
  on a fresh page**. Use it only for genuine top-level openers (e.g.
  `part="Part I — The reading path"`), not for ordinary sections.

- `plant="pepper"` or `plant="saffron"` — identifies the Part for its empty
  plate and sprig slots in the `ledger-leaf` look.
- `sprig="off"` — removes the section sprig of this heading when the front
  matter sets `sprig: on`.
- `stage="…"` — gives a stage name. The toolkit uses the source order to make
  the stage line and the next-stage link.
- `pagebreak="true"` — starts a `ledger-leaf` section on a new page.
- `component-index="true"` — makes an index from the figure IDs in that section.
  The index includes figures before the next section.

Put the end matter in a `::: {.colophon}` block. The `ledger-leaf` look starts
the block on a new page and reserves space for the tailpiece.

### Page flow

Sections flow continuously. A section number does not force a page break. The
heading stays with the text or figure that follows it. Use a pagebreak block to
force a break. In `ledger-leaf`, a heading can also use `pagebreak="true"`:

````markdown
::: {.pagebreak}
:::
````

Use it sparingly, for designed breaks. Never simulate a break with blank lines
or raw `\clearpage`.

---

## 4. Internal links

Link to any `#id` (section, figure, or table) with an ordinary Markdown link:

````markdown
See the [decision packet](#decision-packet) and [the source map](#fig-source-map).
````

- Works in both PDF and HTML.
- **Never** write raw `\hyperlink` / `\hypertarget`. A native `{#id}` is its own
  anchor; the toolkit emits the target. `raw-latex` fails the linter.
- A link to an id with no matching target is flagged (`broken-link`).

For compact evidence codes, keep the visible brackets but make each code its
own native internal link. Point it at a stable anchored entry in an evidence
guide, where the source, supported use, confidence, and limitations are stated:

````markdown
The public price is only an anchor
[[C12-E09](#evidence-c12-e09); [C11-E05](#evidence-c11-e05)].

#### C12-E09 — Rental substitutes {#evidence-c12-e09}

**Supports:** Public price anchors. **Limits:** No observed willingness to pay.
````

Do not link a whole multi-code bracket to one generic source-register page: the
reader must be able to resolve every code independently. Prefer an evidence
guide inside the same PDF over a local companion-file link, which many viewers
block or lose when the PDF is shared. Public URLs belong in the anchored entry,
not on a code whose record is a calculation or internal judgement.

---

## 5. Margin notes (Tufte asides)

Write an aside as a bracketed span at the **very start of a prose paragraph**:

````markdown
[Short note in the right margin. A [link](#some-id) inside it works.]{.aside} The paragraph text continues here.
````

Rules:

- **Only beside plain prose.** Never place an aside next to a table, a figure, or
  a list — the full-width content bleeds into the margin and collides with the
  note. (For a figure/table remark, use its `note=` metadata instead — §7, §8.)
- **Keep it short** (under ~280 characters). A longer note risks overlapping the
  next one, so the build warns and sets it *inline* as a small parenthetical. If
  you see that warning, shorten it or move the content into the body.
- An aside must not carry essential information found nowhere else — it is a
  remark, not a second column.
- The old `` `\aside{...}`{=latex} `` form is deprecated and fails the linter.

---

## 6. Callouts, lanes, stories, and gates

These are the semantic panels. Use them instead of hand-formatting.

**Callout** — a tinted "at a glance" panel:

````markdown
::: {.callout title="Reader checkpoint"}

**Scope.** One or two short paragraphs.

:::
````

`title=` is optional (defaults to "At a glance"). A short callout (up to about
900 characters, ten lines) stays on one page, so its title is never left alone at
the foot of a page; a longer one starts only when eight lines fit, then may break. An id on the callout, as in
`::: {.callout #r-19 title="…"}`, is a link target: `[R-19](#r-19)` works.

**Callout tones** — add a tone class to change the rule and the title ink of a callout. A callout with no tone class keeps the primary ink.

````markdown
::: {.callout .verdict-fail title="Verdict: fail"}
The test failed. State the reason in words, so that the print profile still reads.
:::

::: {.callout .caveat title="Caveat"}
The sample holds only 24 prompts.
:::
````

| Class | Ink of the rule and title | Use |
|:------|:--------------------------|:----|
| `.verdict-fail` | fail ink (terracotta in `riso`) | A result that did not pass. |
| `.caveat` | muted ink | A limit or a condition on the result. |

The tone shows in the `riso` and `saffron` palettes, and in the tagged `accessible` profile. In the `print` profile all inks are gray, so the title and the first words of the callout must carry the meaning. A short callout directly under a heading keeps its heading with it: the heading moves to the next page when the callout does not fit.

**Semantic ink spans** — a bracketed span with one of these classes gives a word or number its meaning. The class sets the ink and the face. Do not set a colour in the source.

````markdown
Throughput [gained 12.4 percent]{.gain}. Latency [lost 3.1 percent]{.loss}.
[Caveat: only 24 prompts.]{.caveat} Gate one: [verdict: pass]{.verdict-pass}.
Gate two: [verdict: fail]{.verdict-fail}. [Label.]{.label} A label leads a list item.
````

| Class | Ink | Face |
|:------|:----|:-----|
| `.gain` | primary ink | text face |
| `.loss` | fail ink | text face |
| `.caveat` | muted ink | text face |
| `.verdict-pass` | primary ink | sans-serif bold |
| `.verdict-fail` | fail ink | sans-serif bold |
| `.label` | body ink | sans-serif bold |

- A span works in a paragraph, a list, a margin note, and a table cell. In a `numeric=` column the cell is set as text, not aligned on the decimal point.
- Colour is never the only cue. Write the sign, the word `loss`, or a mark such as `✓` or `✗` next to a coloured number, so that the `print` profile and a colour-blind reader get the same meaning.
- Use the real minus sign `−` (U+2212) for a negative number, not a hyphen.
- The HTML preview colours the same classes. The tagged profile applies the same inks.

**Lane block** — a coloured source-map lane. `tone` ∈ {`commercial`,
`regulatory`, `execution`, `logistics`, `asset`, `procurement`, `evidence`}:

````markdown
::: {.lane-block tone="commercial" title="Commercial demand"}
Rates, tariffs, contracts, and bookings define what the customer was promised.
:::
````

An unknown `tone` fails the linter (`unknown-tone`).

**Story sequence** — a narrative of steps. Wrap an **ordered list**; each item's
leading **bold phrase** names the point. Its body begins on the same line.

````markdown
::: {.story-sequence}

1. **Asset signal.** A quay crane shows abnormal vibration. See the [source map](#fig-source-map).
2. **Specification ambiguity.** The part has three descriptions across systems.

:::
````

**Gate** — wrap a command in a `.gate` div:

````markdown
::: {.gate}

```bash
pandoc --version
```

:::
````

**Story/roadmap labels** — inside a subsection, the bold phrases `**Tasks**` and
`**Acceptance criteria**` render as styled uppercase labels:

````markdown
### Story S3.1 — Do the thing

**Tasks**

- [ ] First task.

**Acceptance criteria**

- [ ] What must be true to call it done.
````

The deprecated `**Gate**` + code-block pair and the raw `\storystep{…}` /
`\storylabel{…}` macros still render but warn and fail the linter. Use the divs
above.

---

## 7. Figures (diagrams and pre-rendered assets)

Use a native vector figure for new diagrams. Specify its node positions, label widths, and connector routes in the source. Use one geometry plan for its PDF and SVG. [Layout guide](DIAGRAM-LAYOUT.md)

The bracket text supplies the caption. Give each figure an ID and an `alt` description.

````markdown
![Source records feed the evidence layer.](diagram-assets/main-federated-architecture.pdf){#fig-federated alt="Four source groups feed Connectivity and the evidence layer." layout="landscape"}
````

Older documents can contain fenced Mermaid diagrams. The compatibility path supports these sources. A recognized native diagram requires the correct asset for each output.

Layout and metadata attributes:

- `layout="landscape"` gives a wide figure a separate page. The tagged profile keeps that page upright.
- `layout="portrait"` keeps the figure upright in the body. Use it for tall diagrams.
- `title=` — a short label above the figure. `caption=` (mermaid) or the image
  bracket text (asset) — the explanation below it. `note=` — a short margin/inline
  remark owned by the figure (use this, never a `.aside`, next to a figure).
- `alt=` — **always provide it.** It is the screen-reader text alternative and is
  carried into the HTML preview and the accessible (tagged) PDF.
- Mermaid's optional `%%{init}%%` first line is the per-diagram font/box-size dial;
  it is preserved as written. Because a diagram fills its box, the way to make its
  text bigger is a bigger `fontSize` and tighter spacing, not a bigger box.

**A short introduction travels with its figure.** If a paragraph of up to 460 characters comes between a heading and a figure, the three stay on one page when the figure stays legible. On a rotated page, a margin note in that paragraph sets in the text. A list or a second paragraph ends the unit.

If you omit `layout=`, the toolkit uses the asset's aspect ratio to help select the page orientation. Set `layout=` for a specific orientation.

Rendering Mermaid needs `mmdc` + headless Chromium, so build on a machine that
has it. The deprecated `.asset-diagram` fence and trailing `::: {.figure-meta}`
block fail the linter — use the native forms above.

---

## 8. Tables

A plain pipe table with a **native Pandoc caption** that carries the id and
options:

````markdown
| Gate | Meaning | Evidence |
|------|---------|----------|
| G1 | Story is done | Story command passes |

: Gate evidence. {#tbl-gates width="text"}
````

- Small lookup tables stay at text width; denser tables widen to the full span
  automatically. Override with `width="text"` or `width="full"`.
- Give a table an `{#id}` + caption whenever it is cross-referenced. A table with
  an id but no caption is flagged (`table-caption`).

**Visual variant** — `variant=` on the caption:

- `variant="editorial"` *(default)* — booktabs rules, no fill, no zebra. Use for
  reports and evidence tables.
- `variant="operational"` — restrained header fill + zebra rows. Use for dense
  status matrices where scan speed matters.

**Numeric (decimal-aligned) columns** — `numeric=` is a comma-separated list of
1-based column indices:

````markdown
| Line item | Qty | Unit price | Amount |
|:----------|----:|-----------:|-------:|
| Quay crane inspection | 2 | 4,120.00 | 8,240.00 |
| Accessorial handling | 14 | 96.50 | 1,351.00 |

: Charges. {#tbl-charges width="text" numeric="2,3,4"}
````

**Critical rule for numeric columns** (this has crashed the build before):

- A `numeric=` column aligns on the decimal point **only when every body cell is
  a bare number** — digits, grouping commas, one decimal point, optional sign.
  Write `4,120.00`, **not** `AED 4,120.00`. Put the currency word in the **header
  or caption** ("Unit price (AED)"), never in the cell.
- A cell that is *not* a bare number — a range like `35–50`, a `k`/`%` suffix,
  prose, or a currency-worded amount like `AED 42,000` — is now rendered as
  literal right-aligned text instead of crashing, but it **will not
  decimal-align**. So: declare `numeric=` **only for genuinely numeric columns**.
  A column of `AED 35k–50k` or `Senior AED 30k–50k` is a **prose column** — leave
  it as ordinary right-aligned text (`--:`) and do not list it in `numeric=`.

**Wide tables** — by default a table stays in the text measure when small, widens
to full span when denser, and only rotates onto a landscape page if its narrowest
column would otherwise be illegible (with a build warning). Tables are never
shrunk to fit. Pin the behaviour with `layout=` on the caption:

- `layout="text"` / `layout="full"` — force the measure.
- `layout="landscape"` starts the table on a separate page. The tagged profile keeps it upright.
- `layout="transpose"` / `layout="split"` / `layout="appendix"` — accepted by the
  linter as reserved intents, but not yet implemented as distinct transforms; the
  table filter emits a warning and falls back to full-width (`transpose`) or
  landscape (`split`, `appendix`).

A table too wide to be legible even in landscape, with no explicit `layout=`,
**fails the build with an actionable message** — reduce columns, split it, or set
an explicit `layout=`.

A row cannot continue across pages. An oversized row stops the build. The message names the table and the row. Move the long explanation into prose or a list.

A rotated table stays on one page. If it is too tall for that page, the build stops and names the table. Split the table or use an upright layout that can continue across pages.

**Flow around tables** is semantic and automatic:

- An immediately adjacent section/subsection lead (heading plus short
  introduction) travels with a landscape table, so a portrait page is not left
  holding only the title or setup.
- Contiguous prose immediately after a landscape table travels with the rotated
  evidence unit until the next structural boundary (heading, list, table,
  figure, callout, or explicit page break). Use that prose for interpretation,
  caveats, and takeaways that directly belong to the table.
- Upright tables establish their own minimum trailing space. Do not insert blank
  paragraphs, raw LaTeX, or source-only spacer constructs after a table.

Keep these blocks adjacent in the Markdown. A real structural block is an
intentional boundary and will not be pulled across orientations.

Decimal alignment uses `siunitx`; where it is unavailable, numeric columns fall
back to right-aligned text (the build never fails over it).

---

## 9. Code blocks, verbatim, and long prose

A fenced code block renders as a monospace verbatim block:

````markdown
```bash
uv run next-chapter-build report.md
```
````

- Long lines now **wrap** at the text margin (a subtle grey `↪` marks a continued
  line), so a block no longer runs off the right edge. But wrapping is a safety
  net, not a license — a block that needs heavy wrapping reads poorly.
- **Do not fence prose as a code block.** A code fence is for commands, code, or
  data you intend the reader to copy verbatim. Long English sentences,
  instructions, or LLM prompts fenced as ```` ```text ```` become a wall of
  monospace that wraps awkwardly and fights the page (this caused visible
  overflow before wrapping was added). Instead:
  - If it is **reference prose the reader should read**, write it as ordinary
    Markdown — paragraphs, `###` sub-headings, and lists. It then sets in the
    body serif, wraps naturally, and flows across pages.
  - If it is a **reusable block the reader will copy** (a prompt, a template),
    keep it in a fence but **keep the lines short** — hard-wrap the source at a
    sane width (≈ 80 chars) and split long paragraphs into short lines, so each
    line fits the measure without relying on the wrapper.
  - If it is a **quotation or an at-a-glance aside**, use a `> blockquote` or a
    `::: {.callout}` (§6), not a code fence.
- A `.gate` command block (§6) is the one place a short command belongs in
  monospace; keep gate commands to a single short line.

Tufte test: monospace is a *signal* ("this is literal code/data"). If the content
is not literal code the reader will copy, it should be prose, not verbatim.

**Inline code is for literal code only.** Use backticks for a command, a flag, a file
path, a name in code, a git SHA, a `:port`, or a version. Do not put a number, a unit, a
percentage, or an arrow in backticks: write 12.4 percent, 3.1 ms, and 3 → 5 as
plain text, and use `.gain` or `.loss` (§6) when the number needs ink. In the `riso`
and `saffron` palettes the linter warns on a code span that holds only numbers, units,
or arrows (`numeric-code`). It stays silent for a git SHA (`a1b2c3d`), a port (`:18129`),
a semantic version (`1.2.3`), and for a name that holds a digit (`qvgo8`, `bf16`).

---

## 10. Symbols, currency, and emoji

- **Currency `$` renders literally** (`$20`, `$1.88`) — dollar-math is disabled,
  so you never escape currency.
- **These marks are safe everywhere, including table cells:**
  `≥ ≤ ≠ ≈ × ÷ ± · → ← ↔ … − ★ ☆ ✓ ✗`. They are mapped to always-available glyphs.
  The minus sign `−` is U+2212, the real minus; write it for a negative number.
- **Pictographic emoji do NOT render** (🚀 ☕ 🎉 ✅ ❌ …). Use words or the marks
  above — `✓`/`✗`, not `✅`/`❌`; "Yes"/"No" over an emoji. The linter warns on
  unsupported glyphs (`glyph`).
- **Task checkboxes** work: `- [x]` → ruled box with a paprika check, `- [ ]` →
  empty box.
- **Strikethrough** `~~x~~`, **superscript** `^x^`, **subscript** `~x~` all work.
- For a numeric **range**, prefer an en dash `35–50` over a hyphen; either reads,
  but never put a range in a `numeric=` column (§8).

---

## 11. Horizontal rules

`---` lines between blocks are treated as source-only separators and dropped from
the output. Use them freely to keep the Markdown readable.

---

## 12. Build, lint, and preview

````bash
uv run next-chapter-build <input.md> [output.pdf]   # the PDF (primary artifact)
uv run next-chapter-lint  <input.md> [more.md ...]   # check the dialect — run this
uv run next-chapter-html  [--check] <input.md>       # the HTML preview
uv run next-chapter-qa    [--profile digital] <doc.md>  # build + gate + render PNGs
````

The PDF is the primary output. Run the linter before you build it. Run the delivery checks on the PDF for the selected profile and paper size. See [Delivery checks](EXTERNAL-AUTHOR.md#check-the-delivered-pdf).

### Build profiles (`--profile`)

| Profile | Engine | Purpose |
|:--------|:-------|:--------|
| `compatibility` | Prefers Tectonic, then XeLaTeX | Default local build. Allows TeX Gyre fonts. |
| `digital` | Prefers XeLaTeX, then LuaLaTeX | Checks the intended Libertinus faces. |
| `print` | Prefers Tectonic, then XeLaTeX | Uses a gray palette and black links. Inspect table heading contrast. |
| `accessible` | LuaLaTeX | Tagged PDF pilot. Requires a separate check of the final document. |

The tagged profile moves margin notes into the text and keeps wide tables and diagrams upright.
Each table or diagram with `layout="landscape"` starts on a new page.
A table can continue across pages and repeats the column labels.
The tagged profile marks the table header cells with column scope.

The PDF QA command first checks that both headers define the LaTeX names that the filters use.
Run `uv run next-chapter-qa --profile accessible <doc.md>` with `verapdf` on `PATH`.
Inspect the reading order, table headers, and links in the final PDF.
Test the reading order and header announcements with a screen reader when the delivery requires it.
A skipped or failed check leaves verification open.

---

## 13. Lessons learned — read before you write

Every item below is a real failure we have already hit. The **Rule** prevents it.

1. **A landscape table and its explanation can split into three sparse pages.**
   The failure mode is a heading/setup left on portrait, the table alone on
   landscape, then its interpretation back on portrait.
   - **Rule:** keep the semantic unit contiguous. The supported lead is a section
     heading, optional short introduction, optional subsection heading, optional
     short introduction, then the table. Contiguous prose after the table is its
     landscape tail. A heading, list, table, figure, callout, or `.pagebreak`
     deliberately ends the unit; do not insert one unless that boundary is real.

2. **Currency words in a `numeric=` column crash or mis-render.** `AED 35,000`
   made `siunitx` halt with `Invalid number 'ED35'`.
   - **Rule:** numeric columns contain bare numbers only (`35,000`, `42.5`). Put
     the unit in the header/caption. A column of money-with-words or ranges is a
     prose column — don't declare it `numeric=` (§8).

3. **Ranges and `k`/`%` suffixes are not numbers.** `35k–50k`, `15%`, `30–50`
   don't decimal-align and don't belong in `numeric=`.
   - **Rule:** if a column mixes numbers with any letters, symbols, or ranges,
     leave it as ordinary right-aligned text (`--:`).

4. **Emoji silently vanish or turn into tofu.** ✅/❌/🚀 do not render.
   - **Rule:** use `✓`/`✗` and words. Reserve pictographs for nothing.

5. **Asides beside non-prose collide.** An `.aside` next to a table/figure/list
   bleeds into the margin content.
   - **Rule:** asides only at the start of a **prose** paragraph. For a
     figure/table remark use its `note=`.

6. **Manual numbers and body H1s fight the design.** `## 3. Foo` double-numbers;
   a `#` H1 collides with the title page.
   - **Rule:** no manual numbers, no body H1 — `##`/`###`/`####` only, numbered
     automatically.

7. **Raw LaTeX breaks portability and the linter.** `\clearpage`, `\hyperlink`,
   `\vspace`, `\aside{}` in the source.
   - **Rule:** use the semantic equivalent — `::: {.pagebreak}`, a native
     `[link](#id)`, a construct that owns its own spacing.

8. **A near-square diagram lands in the wrong orientation.** Orientation is
   inferred from aspect ratio when `layout=` is absent.
   - **Rule:** keep wide diagrams wide and tall ones tall, and set `layout=`
     explicitly (landscape for wide, portrait for tall).

9. **A figure without `alt=` or caption fails the linter** and produces an
   inaccessible PDF.
   - **Rule:** every figure gets both. Write a genuine one-sentence `alt=`, not a
     restatement of the title.

10. **Front-matter braces/backslashes break the build.** Values are injected into
    LaTeX.
    - **Rule:** plain text only in front matter.

11. **Over-long asides overlap.** A note longer than ~280 chars can collide with
    the next.
    - **Rule:** keep asides to a sentence; move real content into the body.

12. **Prose fenced as a code block overflows.** Long English sentences (e.g. LLM
    prompts) fenced as ```` ```text ```` ran off the right margin, because
    verbatim did not wrap. Wrapping is now on, but heavily-wrapped monospace still
    reads badly.
    - **Rule:** fence only literal code/commands/data the reader will copy, and
      keep those lines short (≈ 80 chars). Write reference prose as ordinary
      Markdown (paragraphs, `###`, lists); use `>` or `::: {.callout}` for a
      quotation or aside. See §9.

---

## 14. Pre-flight checklist

Run this against your draft before building:

- [ ] Front matter has `title`; every value is plain text (no `\`, `{`, `}`).
- [ ] No body `#` H1; no manual `N.` numbers; no heading-level jumps.
- [ ] Every `##` section has a `{#id}` and a `desc="…"`.
- [ ] A landscape table's heading, optional short introduction, optional
      subsection, table, and directly owned trailing interpretation are
      contiguous; structural blocks are used only as real boundaries. (Lesson 1.)
- [ ] Every figure has a caption **and** a genuine `alt=`.
- [ ] Wide diagrams use `layout="landscape"`, tall ones `layout="portrait"`.
- [ ] Every cross-referenced table has `{#id}` + caption.
- [ ] `numeric=` lists only columns whose every cell is a bare number; currency
      words and ranges are NOT in those columns. (Lessons 2–3.)
- [ ] No pictographic emoji; only `✓ ✗ → ≥` -style marks and words. (Lesson 4.)
- [ ] Asides only at the start of prose paragraphs, short, non-essential. (Lesson 5.)
- [ ] Code fences hold only literal code/commands the reader copies, with short
      lines; reference prose is Markdown, not a fenced block. (Lesson 12.)
- [ ] No number, unit, or arrow in backticks; semantic spans carry the ink of a gain,
      a loss, or a verdict, with a word or mark beside the colour. (§6, §9.)
- [ ] No raw LaTeX anywhere in the source. (Lesson 7.)
- [ ] `uv run next-chapter-lint <doc.md>` reports **no errors**.
- [ ] `uv run next-chapter-qa <doc.md>` passes, including its `flow` column. This
      column compares the source with the visible pages: rows and their order,
      column labels, headings with their first lines, and link destinations.
- [ ] `uv run next-chapter-build <doc.md>` completes and the PDF looks right.

---

## 15. Deprecated forms (the linter fails these)

- `` `\aside{...}`{=latex} `` → use `[…]{.aside}`.
- `**Gate**` + code block, `\storystep{…}` → use `::: {.gate}` /
  `::: {.story-sequence}`.
- `.asset-diagram` fence and trailing `::: {.figure-meta}` block → use a native
  figure or a captioned mermaid fence, with id/caption/alt on the block itself.
- Manual section numbers, body H1s, raw hyperref macros — see §3, §4, §12.
