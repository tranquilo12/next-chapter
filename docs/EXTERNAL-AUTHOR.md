# Use next-chapter from another repository

Keep the Markdown and figure sources in the repository that owns the document. Use the same next-chapter checkout for its author guide, renderer, and checks. See [AGENTS.md](../AGENTS.md) for the toolkit architecture and [README.md](../README.md) for local setup.

## Prompt for the author

Copy this prompt. Replace the three bracketed values.

> Use the next-chapter checkout at `[toolkit path]`. Follow `docs/EXTERNAL-AUTHOR.md` in that checkout. Write the Markdown and figure sources in `[source directory]`. Put the PDF and check results in `[output directory]`. Keep the source facts, links, and qualifications. Return the PDF, its source path, and any open defects.

## Write the source

1. Read the [author guide](CONVENTIONS.md).
2. Use the [starter](../templates/starter.md) as a syntax reference.
3. Put the document title in YAML front matter.
4. Start each main section with `##` and a stable ID.
5. Give each main section a short `desc` for the contents.
6. Keep each short introduction next to the table or figure that it explains.
7. Give each figure a caption and an `alt` text alternative.
8. Put figure paths relative to the Markdown file.
9. For a native PDF figure in an HTML preview, supply an SVG with the same file stem.
10. Put units in table headings and give each referenced table a caption and an ID.

Use prose or a list when a long explanation cannot fit in one table row. Use an explicit page break only for an intended page boundary. When a topic recurs, identify it in the body and link to its next occurrence. Use existing heading attributes for short navigation labels. The AD Ports reader edition uses a separate illustration and navigation pass. [Working source example](research/2026-11-pdf-quality/.research/scratch/orchestrator/thread-example.md)

If a source uses collapsible HTML sections, keep their content when you prepare the print source. Move the top-level title into front matter. Give each Mermaid diagram a caption, an ID, and a text alternative. [Source conventions](CONVENTIONS.md)

## Prepare a reading path

Identify the case, question, or decision that a reader must follow across sections. Put a link to the next occurrence near each change. Use the destination heading or figure ID in the link. On a diagram page, give the reader one question that the diagram can answer. For a section change, identify the next subject and its purpose.

For diagrams, use explicit label positions, aligned rows, and measured connectors. Supply a native PDF and a companion SVG. [External diagram example](DIAGRAM-LAYOUT.md#use-from-another-repository)

Give the PDF designer the desired illustration roles in the build brief. For example, request a pepper vine in a clear margin or saffron at a major section change. The available space depends on the rendered paper size, figures, and notes. The AD Ports example uses page measurements from that report. [Reader edition and build method](research/2026-11-pdf-quality/.research/reader-edition/README.md)

2026-11-14: In the `ledger-leaf` look, the margin stage line stands 10 bp lower, so a section sprig keeps 12 pt of clear space above it. This applies with `sprig: on` and with `sprig: off`.

## Build from the source directory

The commands below apply to **new sources with document-relative assets**. Some older documents contain paths relative to their original build directory. Use that directory for those documents until their paths receive a separate check.

This procedure requires a prepared next-chapter checkout and its local tools. The checkout supplies the renderer scripts. The wheel in the local installation test omitted those scripts. [Tool requirements](../README.md#requirements) · [External build test](research/2026-11-pdf-quality/.research/round-1/strand-3-external-authoring.md)

Set the three paths to absolute paths on your computer. Set `SOURCE_NAME` to the Markdown filename. The test used the `compatibility` profile. Select the required profile for the actual document. The local QA run uses Bash 5.

```bash
set -eu
TOOLKIT='/absolute/path/to/next-chapter'
SOURCE_DIR='/absolute/path/to/the/document'
SOURCE_NAME='report.md'
OUT='/absolute/path/to/the/output'
PROFILE='compatibility'

cd "$SOURCE_DIR"
mkdir -p "$OUT"
RUN_DIR=$(mktemp -d "$OUT/run.XXXXXX")
uv run --no-sync --project "$TOOLKIT" next-chapter-lint "$SOURCE_NAME"
uv run --no-sync --project "$TOOLKIT" next-chapter-qa \
  --profile "$PROFILE" --out-dir "$RUN_DIR/qa" "$SOURCE_NAME"
```

For `report.md`, QA writes `$RUN_DIR/qa/report.pdf`, the page images, and `summary.tsv`. Deliver the PDF only after that run passes. A failed retry in an old directory can leave the previous PDF at its usual path. If the reader needs an HTML preview, run the following command from the same shell.

```bash
uv run --no-sync --project "$TOOLKIT" next-chapter-html --check \
  "$SOURCE_NAME" "$RUN_DIR/preview.html" "$RUN_DIR/html-assets"
```

## Check the delivered PDF

The `flow` column in `summary.tsv` compares the source with the visible pages. It checks the table rows and their order, the column labels on each data page, each heading with its first body lines, and each link destination. Read `report-flow.json.txt` when this column fails.

1. Read the build warnings and the QA summary.
2. Compare each rendered figure with the intended source asset.
3. Inspect headings, cells, and diagram labels at the final page size.
4. If you create HTML, inspect the actual figures in the preview.
5. Return the source path, PDF path, toolkit revision, build profile, and unresolved defects.

Hold the final PDF if a required figure, row, column label, or link fails its check. Identify the affected page in the review copy. A row or rotated table that cannot fit stops the build and names the table. A missing native figure stops the build and names the file. [Page flow tests](research/2026-11-pdf-quality/.research/pagination/README.md) · [External test](research/2026-11-pdf-quality/.research/pagination/external-results.json)

The current `accessible` profile failed on the chapter navigation fixture. For a tagged document, check the selected profile, the reading order, and the output links. If required validation fails or skips the file, hold the final PDF. [Navigation test](research/2026-11-pdf-quality/.research/round-1/strand-2-reader-design.md)
