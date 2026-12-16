"""Round 1 polish: check marks, verdicts, table captions, deep headings and the flow check.

The PDF tests build `fixtures/riso-polish.md`. The LaTeX tests run the Lua filters on it and
read the result. The flow-check tests use synthetic pages, so they need no build tools.
"""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

FIXTURE = "fixtures/riso-polish.md"
TEXT_RIGHT = 435.6
BUILD_TOOLS = bool(shutil.which("pandoc") and (shutil.which("tectonic") or shutil.which("xelatex")))
PDF_TOOLS = bool(shutil.which("pdftotext") and shutil.which("pdffonts"))


def _env(**extra: str) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k not in ("NC_PALETTE", "NC_PROFILE")}
    env["SOURCE_DATE_EPOCH"] = "1767225600"
    env.update(extra)
    return env


def _build(repo: Path, out: Path, *flags: str, source: str = FIXTURE) -> Path:
    result = subprocess.run(
        [str(repo / "build-pdf.sh"), *flags, str(repo / source), str(out), str(out.parent / "assets")],
        cwd=repo, env=_env(), capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0 and out.is_file(), result.stdout + result.stderr
    return out


def _fonts(pdf: Path) -> list[dict[str, str]]:
    """The rows of `pdffonts`: name, type, and the emb, sub and uni flags."""
    out = subprocess.run(["pdffonts", str(pdf)], capture_output=True, text=True, check=True).stdout
    rows = []
    for line in out.splitlines()[2:]:
        match = re.match(r"^(\S+)\s+(.+?)\s{2,}\S+\s+(yes|no)\s+(yes|no)\s+(yes|no)\s+\d+\s+\d+\s*$", line)
        assert match, line
        rows.append(dict(zip(("name", "type", "emb", "sub", "uni"), match.groups())))
    return rows


def _filtered_latex(repo: Path, palette: str, profile: str = "compatibility") -> str:
    """The LaTeX body after the story, figure and table filters (no heading shift needed)."""
    result = subprocess.run(
        ["pandoc", str(repo / FIXTURE), "--defaults", str(repo / "defaults/next-chapter.yaml"), "--to", "latex",
         "--lua-filter", str(repo / "pandoc/metadata.lua")],
        cwd=repo, env=_env(NC_PALETTE=palette, NC_PROFILE=profile, NC_SOURCE_DIR=str(repo / "fixtures"),
                           NC_MERMAID_ASSET_DIR="/dev/null", NC_TOOLKIT_DIR=str(repo)),
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.rpartition("\\begin{document}")[2]     # the body, not the header macros


@pytest.fixture(scope="module")
def polish(repo: Path, tmp_path_factory: pytest.TempPathFactory) -> dict[str, Path]:
    if not BUILD_TOOLS or not PDF_TOOLS:
        pytest.skip("PDF build or poppler tools absent")
    pytest.importorskip("fitz")
    root = tmp_path_factory.mktemp("riso-polish")
    return {
        "riso": _build(repo, root / "riso.pdf"),
        "print": _build(repo, root / "print.pdf", "--profile", "print"),
        "default": _build(repo, root / "default.pdf", "--palette", "default"),
    }


# ---------------------------------------------------------------------------
# D1: the check and cross marks keep Unicode text and an embedded OFL face.
# ---------------------------------------------------------------------------
def test_tufte_marks_keep_unicode_text_and_embed_the_symbol_face(polish: dict[str, Path]) -> None:
    for name in ("riso", "print"):
        text = subprocess.run(["pdftotext", "-layout", str(polish[name]), "-"],
                              capture_output=True, text=True, check=True).stdout
        assert "✓ Promoted" in text and "✗ No cut left" in text, name
        assert "✓" in text and "✗" in text
        fonts = _fonts(polish[name])
        assert not [f for f in fonts if "Dingbats" in f["name"]], (name, fonts)
        symbol = [f for f in fonts if "NotoSansSymbols2-Regular" in f["name"]]
        assert symbol, (name, fonts)
        assert all(f["emb"] == "yes" and f["uni"] == "yes" for f in symbol), symbol
        assert all(f["uni"] == "yes" for f in fonts), fonts           # every font maps to Unicode


def test_other_palettes_keep_the_dingbats_marks(polish: dict[str, Path]) -> None:
    fonts = _fonts(polish["default"])
    assert any("Dingbats" in f["name"] for f in fonts), fonts
    assert not [f for f in fonts if "NotoSansSymbols2" in f["name"]], fonts


def test_symbol_font_ships_with_its_licence(repo: Path) -> None:
    assert (repo / "pandoc/fonts/NotoSansSymbols2-Regular.ttf").is_file()
    assert "SIL Open Font License" in (repo / "pandoc/fonts/Noto-OFL.txt").read_text()
    allowlist = (repo / "fixtures/qa-font-allowlist.txt").read_text()
    assert "NotoSansSymbols2-Regular" in allowlist


# ---------------------------------------------------------------------------
# D4 and D5: a verdict never wraps, and a Tufte table body is sans and has no hyphen break.
# ---------------------------------------------------------------------------
def _page_lines(pdf: Path) -> list[tuple[int, dict]]:
    import fitz

    found = []
    with fitz.open(pdf) as doc:
        for number, page in enumerate(doc, start=1):
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    spans = [s for s in line["spans"] if s["text"].strip()]
                    if spans:
                        found.append((number, {
                            "text": "".join(s["text"] for s in line["spans"]).strip(),
                            "bbox": tuple(line["bbox"]),
                            "fonts": {s["font"] for s in spans},
                        }))
    return found


def test_verdicts_stay_on_one_line(repo: Path, polish: dict[str, Path]) -> None:
    source = (repo / FIXTURE).read_text()
    # PyMuPDF drops the kerned gap after a mark, so compare the text without spaces. A verdict
    # that wrapped would leave its mark and its words in two lines, and the count would fall.
    squeeze = lambda text: re.sub(r"\s+", "", text)
    lines = [squeeze(ln["text"]) for _, ln in _page_lines(polish["riso"])]
    for verdict in ("✓ Promoted", "✗ No cut left"):
        printed = sum(text.count(squeeze(verdict)) for text in lines)
        assert printed == source.count(verdict) >= 5, (verdict, printed)


def test_tufte_table_text_is_sans_and_never_hyphenated(polish: dict[str, Path]) -> None:
    lines = [ln for _, ln in _page_lines(polish["riso"])]
    row = next(ln for ln in lines if ln["text"].startswith("Draft shortlist"))
    assert any("LibertinusSans" in f for f in row["fonts"]) and not any("Newsreader" in f for f in row["fonts"]), row
    body = [ln for ln in lines if ln["text"].startswith(("Run log", "Bench ", "Draft", "Wide", "Alpha"))]
    assert body
    assert not [ln for ln in lines if re.search(r"\w-$", ln["text"])], "a line ends at a hyphen break"


# ---------------------------------------------------------------------------
# D6: a Tufte caption sits inside its table block and spans the full measure.
# ---------------------------------------------------------------------------
def test_tufte_captions_span_the_full_measure_on_the_page_of_their_rows(polish: dict[str, Path]) -> None:
    import fitz

    with fitz.open(polish["riso"]) as doc:
        pages = [page.get_text() for page in doc]
    lines = _page_lines(polish["riso"])
    for caption, first_row in (("Seven experiments", "Draft shortlist"), ("Twelve steps", "Draft")):
        cap = next((n, ln) for n, ln in lines if ln["text"].startswith(caption))
        row = next(n for n, text in enumerate(pages, start=1) if first_row in text and n >= cap[0])
        assert cap[0] == row, (caption, cap[0], row)
        assert cap[1]["bbox"][2] > TEXT_RIGHT + 60, cap       # the caption runs into the margin column
        assert any("LibertinusSans-Bold" in f for f in cap[1]["fonts"])


def test_caption_is_embedded_once_in_the_tufte_table_block(repo: Path) -> None:
    latex = _filtered_latex(repo, "riso")
    for caption in ("Seven experiments and their verdicts.", "Twelve steps with a long run."):
        assert latex.count(caption) == 1, caption          # never also set before the block
    seven = latex.index("Seven experiments and their verdicts.")
    opened = latex.rindex("\\begin{fullwidth}", 0, seven)     # the caption is inside an open block
    assert "\\end{fullwidth}" not in latex[opened:seven]
    assert re.search(r"\\ncfiguretitle\{Seven experiments[^\n]*\n\\noindent\\begin\{tabularx\}", latex)
    # The tall table breaks, and its caption is one full-measure row in the first head.
    twelve = latex[latex.index("\\begin{xltabular}"):]
    head = twelve[:twelve.index("\\endfirsthead")]
    assert re.search(r"\\multicolumn\{6\}\{@\{\}p\{\\ncfullwidth\}@\{\}\}\{\\RaggedRight "
                     r"\\ncfiguretitletext\{Twelve steps", head), head
    assert head.index("\\multicolumn") < head.index("\\toprule")
    continuation = twelve[twelve.index("\\endfirsthead"):twelve.index("\\endhead")]
    assert "Twelve steps" not in continuation                  # a continuation page repeats the labels only


def test_tufte_flow_breaks_only_tall_tables(repo: Path) -> None:
    latex = _filtered_latex(repo, "riso")
    assert latex.count("\\begin{xltabular}") == 1             # the twelve row table
    assert latex.count("\\begin{tabularx}") == 3              # seven rows, eight rows and the text table


def test_other_palettes_keep_the_caption_before_the_table(repo: Path) -> None:
    latex = _filtered_latex(repo, "default")
    assert "\\ncfiguretitletext" not in latex
    assert "\\nciftufte" not in latex
    seven = latex.index("\\ncfiguretitle{Seven experiments")
    assert "\\begin{fullwidth}" not in latex[seven - 40:seven]


def test_header_titles_keep_no_page_break_in_the_tufte_palettes(repo: Path) -> None:
    for name in ("pandoc/pdf-header.tex", "pandoc/pdf-header-accessible.tex"):
        text = (repo / name).read_text()
        title = text[text.index("\\newcommand{\\ncfiguretitle}"):text.index("\\newcommand{\\ncfiguretitlewithnote}")]
        assert "\\par\\nciftufte{\\nopagebreak}{}\\addvspace{4pt}\\nciftufte{\\nopagebreak}{}" in title, name
        assert "\\newcommand{\\ncfiguretitletext}" in text, name
    reader = (repo / "pandoc/reader-edition.tex").read_text()
    assert "\\par\\nopagebreak\\addvspace{4pt}\\nopagebreak" in reader


@pytest.mark.parametrize(("rows", "span", "fillers"),
                         [(7, "full", (11, 12)), (14, "full", (15, 16)), (5, "text", (13, 14))])
def test_table_link_lands_on_the_page_of_its_caption(repo: Path, tmp_path: Path, rows: int, span: str,
                                                     fillers: tuple[int, ...]) -> None:
    """A whole table, a breaking table and a text-width table, each placed at the foot of a page and
    just past it. The link in the first paragraph must open the page of the caption and of the first row."""
    if not BUILD_TOOLS:
        pytest.skip("PDF build tools absent")
    fitz = pytest.importorskip("fitz")
    filler = "A short filler paragraph of about one line of running text."
    body = "\n".join(f"| Rowkey{r:02d} | Value {r} | {r}.5 | {r}.25 | Note {r} |" for r in range(1, rows + 1))
    for count in fillers:
        source = tmp_path / f"link-{rows}-{span}-{count}.md"
        source.write_text(
            "---\ntitle: Link\npalette: riso\ncontents: false\ntables: flow\npaper: letter\n---\n\n"
            "## Section {#sec}\n\nSee [the probe table](#tbl-probe).\n\n" + "\n\n".join([filler] * count)
            + "\n\n| Name | Detail | Alpha | Beta | Comment |\n|:--|:--|--:|--:|:--|\n" + body + "\n\n"
            f': Strandcaption for the probe table. {{#tbl-probe width="{span}"}}\n\nText after the table.\n'
        )
        pdf = _build(repo, tmp_path / f"link-{rows}-{span}-{count}.pdf", source=str(source))
        with fitz.open(pdf) as doc:
            names = doc.resolve_names()
            link = next(lk for lk in doc[0].get_links() if lk.get("kind") in (fitz.LINK_GOTO, fitz.LINK_NAMED))
            target = link["page"] if link["kind"] == fitz.LINK_GOTO else names[link["nameddest"]]["page"]
            caption = next(i for i, page in enumerate(doc) if "Strandcaption" in page.get_text())
            first_row = next(i for i, page in enumerate(doc) if "Rowkey01" in page.get_text())
            assert target == caption == first_row, (rows, span, count, target, caption, first_row)


def test_reader_edition_sets_the_embedded_caption_in_its_own_title_style(repo: Path, tmp_path: Path) -> None:
    if not BUILD_TOOLS:
        pytest.skip("PDF build tools absent")
    fitz = pytest.importorskip("fitz")
    source = tmp_path / "reader.md"
    source.write_text((repo / FIXTURE).read_text().replace("contents: false\n", "edition: reader\n", 1))
    pdf = _build(repo, tmp_path / "reader.pdf", source=str(source))
    flow = subprocess.run([sys.executable, str(repo / "scripts/check_pdf_flow.py"), str(source), str(pdf)],
                          capture_output=True, text=True, check=False)
    assert flow.returncode == 0 and "0 issues" in flow.stdout, flow.stdout + flow.stderr
    with fitz.open(pdf) as doc:
        lines = [(l["spans"][0], "".join(s["text"] for s in l["spans"]).strip())
                 for page in doc for b in page.get_text("dict")["blocks"] for l in b.get("lines", []) if l["spans"]]
    caption = next(span for span, text in lines if text.startswith("Seven experiments"))
    assert "Newsreader" in caption["font"] and abs(caption["size"] - 10.5) < 0.2, caption   # the reader's serif title


@pytest.mark.skipif(not shutil.which("lualatex") or not PDF_TOOLS, reason="lualatex or poppler absent")
def test_accessible_profile_keeps_the_marks_and_the_symbol_font(repo: Path, tmp_path: Path) -> None:
    pdf = _build(repo, tmp_path / "accessible.pdf", "--profile", "accessible")
    text = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True).stdout
    assert "✓" in text and "✗" in text
    fonts = _fonts(pdf)
    assert not [f for f in fonts if "Dingbats" in f["name"]], fonts
    assert any("NotoSansSymbols2-Regular" in f["name"] and f["uni"] == "yes" for f in fonts), fonts
    flow = subprocess.run([sys.executable, str(repo / "scripts/check_pdf_flow.py"), str(repo / FIXTURE), str(pdf)],
                          capture_output=True, text=True, check=False)
    assert flow.returncode == 0 and "0 issues" in flow.stdout, flow.stdout + flow.stderr


# ---------------------------------------------------------------------------
# D6: an explicit `maxh=` also limits the room that a portrait figure reserves.
# ---------------------------------------------------------------------------
def _figure_reserve(repo: Path, tmp_path: Path, attrs: str) -> float:
    """The \\needspace fraction that the figure filter writes before a portrait figure."""
    body = ("This paragraph is long enough that it is not a short introduction. It repeats a few plain "
            "sentences so that the filter treats it as body text and not as a lead. The figure that follows "
            "is wide and short, so it needs less room than a tall one. The extra sentences keep this "
            "paragraph above the limit of four hundred and sixty characters for a short lead. Without them "
            "the heading and this text would be pulled together with the figure.")
    source = tmp_path / f"figure-{abs(hash(attrs))}.md"
    source.write_text(
        "---\ntitle: Probe\npalette: riso\ncontents: false\n---\n\n## Section {#sec}\n\n" + body + "\n\n"
        "![A wide, short figure.](docs/diagram-assets/main-component-a.pdf){#fig-probe "
        f'alt="A wide short diagram." layout="portrait"{attrs}}}\n\nText after the figure.\n'
    )
    result = subprocess.run(
        ["pandoc", str(source), "--defaults", str(repo / "defaults/next-chapter.yaml"), "--to", "latex",
         "--lua-filter", str(repo / "pandoc/metadata.lua")],
        cwd=repo, env=_env(NC_PROFILE="compatibility", NC_SOURCE_DIR=str(tmp_path),
                           NC_MERMAID_ASSET_DIR=str(tmp_path / "assets"), NC_TOOLKIT_DIR=str(repo)),
        capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0, result.stderr
    body_tex = result.stdout.rpartition("\\begin{document}")[2]
    before_figure = body_tex[:body_tex.index("\\hypertarget{fig-probe}")]
    return float(re.findall(r"\\needspace\{([0-9.]+)\\textheight\}", before_figure)[-1])


def test_explicit_maxh_limits_the_reserve_of_a_portrait_figure(repo: Path, tmp_path: Path) -> None:
    default = _figure_reserve(repo, tmp_path, "")
    limited = _figure_reserve(repo, tmp_path, ' maxh="0.30"')
    assert limited < default - 0.08, (limited, default)       # the wide, short figure needs less room
    assert limited - 0.30 < 0.20, limited                     # about maxh, plus its title and gaps
    # An author who gives no `maxh` keeps the earlier reserve: the AD Ports reports stay as they were.
    assert default == pytest.approx(_figure_reserve(repo, tmp_path, ' maxh=""'), abs=1e-9)


# ---------------------------------------------------------------------------
# D6: a fourth level heading reserves its lines before its link target.
# ---------------------------------------------------------------------------
def test_deep_heading_reserve_comes_before_the_heading_in_tufte_only(repo: Path) -> None:
    latex = _filtered_latex(repo, "riso")
    fourth = latex.index("\\subsubsection{A fourth level heading}")
    assert latex[:fourth].rstrip().endswith("\\needspace{4\\baselineskip}")
    # A heading that follows a heading gets no reserve of its own: the filters pull them together.
    sub = latex.index("\\subsection{A subsection}")
    assert not latex[:sub].rstrip().endswith("\\needspace{4\\baselineskip}")
    plain = _filtered_latex(repo, "default")
    assert "\\needspace{4\\baselineskip}" not in plain
    shared = (repo / "pandoc/header/shared.tex").read_text()
    assert "\\preto{\\subsubsection}{\\nciftufte{\\needspace{3\\baselineskip}}{}}" in shared
    assert "\\preto{\\paragraph}{\\nciftufte{\\needspace{4\\baselineskip}}{}}" in shared


def test_fourth_level_anchor_stays_on_the_page_of_its_heading(repo: Path, tmp_path: Path) -> None:
    if not BUILD_TOOLS:
        pytest.skip("PDF build tools absent")
    fitz = pytest.importorskip("fitz")
    filler = "A short filler paragraph of about one line of running text."
    after = ("Text under the heading keeps going for three lines or more. " * 2).strip()
    more = ("More text after the heading to fill out the page. " * 3).strip()
    checked = 0
    for count in range(18, 26):               # the heading falls across the foot of the first page
        source = tmp_path / f"anchor-{count}.md"
        source.write_text(
            "---\ntitle: Anchor\npalette: riso\ncontents: false\n---\n\n## Section {#sec}\n\n### Sub {#sub}\n\n"
            + "\n\n".join([filler] * count)
            + f"\n\n#### Anchor heading {{#anchor-h}}\n\n{after}\n\n{more}\n"
        )
        pdf = _build(repo, tmp_path / f"anchor-{count}.pdf", source=str(source))
        with fitz.open(pdf) as doc:
            names = doc.resolve_names()
            target = next(v["page"] for k, v in names.items() if k.startswith(("subsubsection", "paragraph")))
            text_page = next(i for i, page in enumerate(doc) if "Anchor heading" in page.get_text())
            assert target == text_page, (count, target, text_page)
            checked += 1
    assert checked == 8


# ---------------------------------------------------------------------------
# D6: the two false alarms of scripts/check_pdf_flow.py, on synthetic pages.
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def flow(repo: Path):
    pytest.importorskip("pymupdf")
    spec = importlib.util.spec_from_file_location("check_pdf_flow_under_test", repo / "scripts/check_pdf_flow.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _tables(markdown: str) -> list[dict]:
    result = subprocess.run(["pandoc", "-f", "markdown+pipe_tables", "-t", "json"], input=markdown,
                            capture_output=True, text=True, check=True)
    return [b for b in json.loads(result.stdout)["blocks"] if b["t"] == "Table"]


def _page(flow, rows: list[tuple[float, list[tuple[float, str]]]]):
    """A Letter page whose lines are given as (top, [(x, word)]). Each word is 10 pt tall."""
    words = []
    for top, cells in rows:
        for x, text in cells:
            words.append(flow.Word(x, top, x + 6 * len(text), top + 10, text, flow.normalized(text),
                                   "LibertinusSans", 8.5))
    page = flow.Page(index=0, label="1", width=612.0, height=792.0, landscape=False, words=words)
    page.lines = flow.visual_lines(words)
    return page


def test_flow_check_does_not_match_one_line_for_two_rows(flow) -> None:
    # Row A is "Gloss | inflation". The key of row B is the key of row A plus the text of the
    # next cell. The words of row A's second column read as the rest of row B's first cell, so
    # row B once matched the line of row A. Row A then had no words left and was reported as
    # missing characters from its source cells.
    block = _tables("| Term | Detail | Count |\n|:--|:--|--:|\n| Gloss | inflation | 3 |\n"
                    "| Glossinflation | check | 4 |\n")[0]
    page = _page(flow, [
        (90, [(72, "Term"), (200, "Detail"), (300, "Count")]),
        (120, [(72, "Gloss"), (200, "inflation"), (300, "3")]),
        (140, [(72, "Glossinflation"), (200, "check"), (300, "4")]),
    ])
    reader = flow.Reader([page], "")
    record = reader.check_table(block, [])
    assert reader.issues == []
    assert record["rows_found"] == 2
    assert len(reader.matched) == 2          # each row took its own visual line


def test_flow_check_keeps_a_merged_first_cell_between_its_rows(flow) -> None:
    # A merged first cell prints between the rows it spans. The next row can start above the
    # bottom of the line that holds the merged cell, so the search must not skip by the line bottom.
    block = _tables("| Group | Item | Value |\n|:--|:--|--:|\n| Env | Pressure | 1 |\n"
                    "| | Temperature | 2 |\n")[0]
    page = _page(flow, [
        (90, [(72, "Group"), (150, "Item"), (300, "Value")]),
        (120, [(72, "Env"), (150, "Pressure"), (300, "1")]),
        (128, [(150, "Temperature"), (300, "2")]),           # starts above the bottom of the line at 120
    ])
    reader = flow.Reader([page], "")
    record = reader.check_table(block, [])
    assert reader.issues == []
    assert record["rows_found"] == 2


def test_flow_check_counts_only_the_labels_above_each_table(flow) -> None:
    # Two tables on one page print the same column labels. The labels of the first table sit
    # far above the second table, outside LABEL_REACH, so they are not a second copy.
    first, second = _tables(
        "| Term | Detail |\n|:--|:--|\n| Alpha | one |\n\n| Term | Detail |\n|:--|:--|\n| Delta | two |\n")
    page = _page(flow, [
        (100, [(72, "Term"), (200, "Detail")]),
        (120, [(72, "Alpha"), (200, "one")]),
        (400, [(72, "Term"), (200, "Detail")]),
        (420, [(72, "Delta"), (200, "two")]),
    ])
    assert 400 - flow.LABEL_REACH > 100            # the first labels are out of reach of the second table
    reader = flow.Reader([page], "")
    reader.check_table(first, [])
    reader.check_table(second, [])
    assert reader.issues == []

    # Two copies inside the reach of one table are still reported.
    stacked = _page(flow, [
        (100, [(72, "Term"), (200, "Detail")]),
        (112, [(72, "Term"), (200, "Detail")]),
        (130, [(72, "Alpha"), (200, "one")]),
    ])
    reader = flow.Reader([stacked], "")
    reader.check_table(first, [])
    assert any("prints its column labels 2 times" in issue for issue in reader.issues), reader.issues


def test_flow_check_moves_below_the_last_row_of_a_table(flow) -> None:
    block = _tables("| Term | Detail |\n|:--|:--|\n| Alpha | one |\n")[0]
    page = _page(flow, [(90, [(72, "Term"), (200, "Detail")]), (120, [(72, "Alpha"), (200, "one")])])
    reader = flow.Reader([page], "")
    reader.check_table(block, [])
    # After the table the reader stands below the last row, so the next block starts after it.
    assert reader.y == pytest.approx(130.0)


def test_unicode_minus_is_a_native_glyph_in_tufte_palettes_only(repo: Path) -> None:
    """U+2212 prints through the text font in Tufte palettes. Other palettes keep the math hyphen."""
    tex = (repo / "pandoc/header/shared.tex").read_text(encoding="utf-8")
    lines = [ln for ln in tex.splitlines() if ln.startswith("\\newunicodechar{\u2212}")]
    assert lines == ['\\newunicodechar{\u2212}{\\nciftufte{\\symbol{"2212}}{\\ensuremath{-}}}'], lines
    # The character is active, so a literal minus inside its own definition would recurse forever.
    body = lines[0][len("\\newunicodechar{\u2212}"):]
    assert "\u2212" not in body, body
