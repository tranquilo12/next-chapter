# Diagrams with explicit positions

Use an explicit layout when readers must follow records, decisions, or evidence between sections. The author sets node positions, column widths, and connector sides. The shared renderer measures the actual letters. It uses the same geometry for the PDF and the SVG.

The source lists the nodes and directed edges. The layout puts them on the page. Each `Place` specifies a horizontal center, heading center height, wrap width, and optional left alignment. Coordinates start at the top left. One unit equals one PDF point.

A `Route` can specify endpoints, intermediate turns, and separate input positions on one heading. [Renderer](../scripts/diagram_layout.py) · [Graph spec](../scripts/diagram_graph.py) · [Sample diagrams](../scripts/generate_sample_diagrams.py)

`Graph.render()` requires an explicit `Layout`.

## Align a connector

1. Put related headings on a common row.
2. Put a transfer heading midway between its two branch lines.
3. Choose the source and target sides.
4. If left-aligned headings of different lengths form a vertical chain, set port offsets on one common center line.
5. Give each return path a separate lane when its meaning differs from the forward path.
6. Use distinct input positions when two line patterns enter the same side.
7. Check the result at its final size in the report.

Horizontal connectors meet the painted heading center. Vertical connectors use the heading's horizontal center plus any port offset and clear the entire text group. The checker rejects a sideways step shorter than 12 pt between two runs in one direction. The standard clear space is 3.5 pt. Shared strokes print once so that a dashed handoff stays visible at a junction. The colored headings retain the source categories. A diagram key describes the meaning of its own edges.

The bundled sample generator (`scripts/generate_sample_diagrams.py`) demonstrates landscape pipeline diagrams, feedback loops, and portrait state models.

## Use from another repository

Use the next-chapter checkout for the Python modules. Keep the graph source, generated assets, and Markdown in the repository that owns the document.

Save this example as `draw_records.py` in the source directory. The three headings share a baseline. The middle heading has a longer description.

~~~python
from pathlib import Path

from diagram_graph import Graph, GNode
from diagram_layout import Layout, Place, Route

graph = Graph()
graph.node(GNode("source", "Source record", [], "evidence"))
graph.node(GNode("transfer", "Connectivity", ["APIs and EDI"], "commercial"))
graph.node(GNode("ledger", "Event ledger", [], "record"))
graph.edge("source", "transfer")
graph.edge("transfer", "ledger")

layout = Layout(
    width=385,
    height=156,
    nodes={
        "source": Place(51, 75, 88),
        "transfer": Place(191, 75, 130),
        "ledger": Place(328, 75, 95),
    },
    routes={
        ("source", "transfer"): Route("east", "west"),
        ("transfer", "ledger"): Route("east", "west"),
    },
)
graph.render("records", "Record transfer", layout=layout, output_dir=Path("figures"))
~~~

Set `TOOLKIT` to the absolute checkout path. Run the command from the source directory.

~~~sh
TOOLKIT=/absolute/path/to/next-chapter
PYTHONPATH="$TOOLKIT/scripts" "$TOOLKIT/.venv/bin/python" draw_records.py
~~~

Reference the PDF in Markdown. Keep the SVG in the same directory with the same file stem.

~~~markdown
![A record passes through connectivity to the ledger.](figures/records.pdf){#record-transfer alt="The source connects to the event ledger through Connectivity." layout="portrait"}
~~~

The PDF build uses the native PDF. The HTML build uses its SVG companion. A document-relative pair takes precedence over a conflicting working-directory file. The native figure path fails when its required format is missing.

Older reports can still use their established working-directory base. [External author procedure](EXTERNAL-AUTHOR.md)

## Tools and checks

The renderer measures the labels with Libertinus. It uses PGF/TikZ for PDF output. The SVG contains the fonts and uses the same text and paths.

Run these commands from the toolkit root to regenerate the bundled sample figures, compile the starter document, and verify geometry and page flow in a clean temporary directory:

~~~sh
(
  set -eu
  toolkit="$PWD"
  run_dir=$(mktemp -d)
  printf 'Review files: %s\n' "$run_dir"
  mkdir -p "$run_dir/fixtures/diagram-assets"
  cp templates/starter.md "$run_dir/starter.md"
  cd "$run_dir"
  export SOURCE_DATE_EPOCH=1767225600
  "$toolkit/.venv/bin/python" "$toolkit/scripts/generate_sample_diagrams.py" --palette ledger-leaf --out fixtures/diagram-assets
  "$toolkit/build-pdf.sh" --palette default starter.md starter.pdf
  "$toolkit/.venv/bin/python" "$toolkit/scripts/check_diagram_layout.py" \
    --assets fixtures/diagram-assets --report starter.pdf
  "$toolkit/.venv/bin/python" "$toolkit/scripts/check_pdf_flow.py" starter.md starter.pdf
)
~~~

The diagram checker verifies viewBox origin, label clearance, connector crossings, SVG/PDF geometry parity, and placed font size for every `.svg`/`.pdf` pair in `--assets`. See [Delivery checks](EXTERNAL-AUTHOR.md#check-the-delivered-pdf).
