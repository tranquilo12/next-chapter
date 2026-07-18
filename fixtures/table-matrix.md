---
title: "Next Chapter Table Matrix Fixture"
subtitle: "Full table system coverage — widths, alignment, spans, long tables"
date: "Last updated 18 July 2026"
footer: "Next Chapter Table Matrix"
---

This fixture exercises the complete table system: every width surface, every
alignment, single and multiple header rows, colspan/rowspan, row-header columns,
multiple bodies, long-table continuation, and awkward cell content. Build it at
both Letter and A4 (`--paper both`) to confirm the vertical break/pagination
behaviour on each paper.

## Alignment coverage {#alignment}

### Left, center, right, and mixed

| Left label   |   Centered    | Right value |
|:-------------|:-------------:|------------:|
| Alpha        |     mid       |       1,240 |
| Bravo        |    centre     |          96 |
| Charlie      |   balanced    |      12,401 |

: Left / center / right alignment. The first column is left, the second centered, the third right. Confirms each `:`-alignment maps to the matching column type. {#tbl-align width="text"}

### Decimal and mixed prose/number

| Line item             | Qty | Unit price | Amount   |
|:----------------------|----:|-----------:|---------:|
| Quay crane inspection |   2 |   4,120.00 | 8,240.00 |
| Accessorial handling  |  14 |      96.50 | 1,351.00 |
| Expedited freight     |   1 |  12,400.75 | 12,400.75|

: Decimal-aligned numeric columns beside a left prose column. Columns 2–4 align on the decimal point; the prose column stays left. {#tbl-decimal width="text" numeric="2,3,4"}

## Header and body structure {#structure}

### Multiple header rows with a spanning top row

+------------+---------+---------+---------+---------+
| Region     | Inbound           | Outbound          |
+============+=========+=========+=========+=========+
|            | Units   | Value   | Units   | Value   |
+============+=========+=========+=========+=========+
| North      | 1,204   | 48,160  | 980     | 39,200  |
+------------+---------+---------+---------+---------+
| South      | 2,110   | 84,400  | 1,760   | 70,400  |
+------------+---------+---------+---------+---------+
| East       | 640     | 25,600  | 512     | 20,480  |
+------------+---------+---------+---------+---------+

: Two-row header with a spanning top row. The top row's "Inbound"/"Outbound" each span two sub-columns; the second header row labels Units/Value. Confirms multiple header rows and header colspan. {#tbl-multihead width="full"}

### Rowspan row-header (vertical merge)

+------------+-------------+--------------+
| Lane       | Signal      | Action       |
+============+=============+==============+
| Asset      | Vibration   | Inspect      |
+            +-------------+--------------+
|            | Temperature | Cool down    |
+------------+-------------+--------------+
| Commercial | Quote drift | Re-quote     |
+------------+-------------+--------------+

: Rowspan row-header. The "Asset" lane cell spans two rows (a vertical merge), vertically centred over its two signal rows; "Commercial" occupies a single row. {#tbl-rowspan width="text"}

### Row-header column and column span

+-------------------+---------------------------------------+
| Source            | Signals                               |
+===================+==================+====================+
| Asset lane        | Vibration        | Temperature        |
+-------------------+------------------+--------------------+
| Commercial lane   | Quote drift      | Invoice mismatch   |
+-------------------+------------------+--------------------+
| Regulatory lane   | Filing gap       | Deadline slip      |
+-------------------+------------------+--------------------+

: Row-header first column with a column-spanning header. The "Signals" heading spans both signal columns; the left column acts as a row header. {#tbl-rowheader width="text"}

### Long continuation table with a footer

| Story | Focus                      | Gate                                  | Evidence            |
|-------|----------------------------|---------------------------------------|---------------------|
| E0.1  | Refactor package layout    | `uv run pytest tests/test_cli.py`     | import paths stable |
| E0.2  | Normalize state store      | `uv run pytest tests/test_state.py`   | cursors persist     |
| E0.3  | Harden OAuth path          | `uv run pytest tests/test_auth.py`    | token refresh works |
| E0.4  | Add run logging            | `uv run pytest tests/test_reports.py` | audit rows written  |
| E0.5  | Add fake services          | `uv run pytest tests/test_fakes.py`   | no live APIs        |
| E1.1  | Review merge plan          | `uv run pytest tests/test_merge.py`   | candidates scored   |
| E1.2  | Execute merge safely       | `uv run pytest tests/test_exec.py`    | dry-run default     |
| E1.3  | Preserve provenance        | `uv run pytest tests/test_prov.py`    | before/after IDs    |
| E1.4  | Reconcile leftovers        | `uv run pytest tests/test_recon.py`   | leftover report     |
| E1.5  | Emit final summary         | `uv run pytest tests/test_sum.py`     | totals reconcile    |

: Long continuation table. Tall enough to promote to the breakable renderer, which repeats the header row on each page and shows the final foot. Cells carry inline `code`. {#tbl-long}

## Awkward content {#content}

### Long URLs, code, lists, footnotes, and Unicode

| Field       | Value                                                                 |
|:------------|:----------------------------------------------------------------------|
| Endpoint    | `https://api.example.com/v2/organizations/9f3/resources?expand=all`   |
| Code        | Run `uv run next-chapter-qa --paper both` to build the matrix.            |
| Steps       | First fetch; then verify; finally publish.[^note]                     |
| Currency    | €1.234,56 · £987.65 · ¥12,000 · 50% ± 3%                              |
| Unicode     | café — naïve — “curly” — ‘quotes’ — em—dash — →                        |

: Awkward cell content. Long URLs and code should break within the cell without bleeding past the margin; the footnote resolves; Unicode and currency glyphs render. {#tbl-awkward width="full"}

[^note]: This footnote is referenced from inside a table cell and must resolve at the page foot.

### Explicit landscape (wide)

| Workstream | Q1  | Q2  | Q3  | Q4  | FY   | Owner      | Status      | Risk         |
|:-----------|----:|----:|----:|----:|-----:|:-----------|:------------|:-------------|
| Revenue    | 100 | 120 | 140 | 160 |  520 | Finance    | on plan     | token drift  |
| Cost       |  60 |  62 |  70 |  80 |  272 | Operations | rising      | stale cursor |
| Margin     |  40 |  58 |  70 |  80 |  248 | Finance    | improving   | overconfident|

: Explicitly landscaped wide table. Nine columns pinned to a rotated page via `layout="landscape"`; confirms the title rides onto the landscape page with the table. {#tbl-wide layout="landscape"}

## Boundary behaviour {#boundary}

The paragraphs below push the next table toward a page boundary so its
keep-together reservation (`\needspace`) is exercised: the heading, caption, and
table opening should stay together rather than stranding the heading at the foot
of a page.

Operations run in cycles. Each cycle ingests signals, checks them against policy,
produces a cited answer, and records an audit entry. The point of the boundary
fixture is not the prose but the vertical placement of the table that follows it,
so this paragraph simply consumes vertical space in a predictable way. It repeats
the same idea a second time to fill more of the column and push the table lower on
the page, closer to the boundary where the reservation logic matters most.

### Table near a page boundary

| Gate | Meaning                 | Evidence               |
|------|-------------------------|------------------------|
| G1   | Story is done           | Story command passes   |
| G2   | Epic is done            | Story set passes       |
| G3   | Local system is trusted | One cited founder answer|

: Table near a page boundary. Confirms the heading + caption + table opening are kept together by the needspace reservation rather than split across the boundary. {#tbl-boundary width="text"}
