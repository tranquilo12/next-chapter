"""Artifact checks for the opt-in untagged reader edition."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import fitz
import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = '''---
title: Reader proof
subtitle: A short field guide
footer: Reader proof
palette: {palette}
edition: reader
contentsintro: Find the useful parts.
---

## First section {{#first part="Part I — Start" desc="A single description."}}

[The margin note is upright.]{{.aside}} Read the [table](#tbl-example){{.pageref}} and the [second section](#second). Run `next-chapter-build`.

### The table

The table gives one value.

| Label | Value | Detail |
|---|---:|:---|
| One | 12 | Test a $0.05\u00a0canary and 1,344.5\u00a0tok/s throughput. |

: Example table {{#tbl-example}}

## Second section {{#second part="Part II — Continue"}}

The next section follows.

::: {{.pagebreak}}
:::

## Notes {{#notes .unnumbered}}

This sentence appears on the notes page.
'''


@pytest.mark.skipif(not all(shutil.which(x) for x in ("xelatex", "pandoc")), reason="PDF build tools absent")
@pytest.mark.parametrize("palette,paper", [("riso", "letter"), ("saffron", "a4")])
def test_reader_pdf(tmp_path, palette, paper, monkeypatch):
    monkeypatch.delenv("NC_PALETTE", raising=False)
    source = tmp_path / "reader.md"
    output = tmp_path / "reader.pdf"
    source.write_text(SOURCE.format(palette=palette))
    subprocess.run([str(ROOT / "build-pdf.sh"), "--engine", "xelatex", "--paper", paper,
                    str(source), str(output)], cwd=ROOT, check=True, capture_output=True, text=True)
    with fitz.open(output) as doc:
        first = doc[0].get_text()
        assert "Reader proof" in first and "Contents" in first
        assert first.count("Find the useful parts.") == 1
        assert first.count("A single description.") == 1
        assert "Part I" in first and "Part II" in first
        notes_page = next(p.number for p in doc if "This sentence appears" in p.get_text())
        notes_bookmark = next(page for _, title, page in doc.get_toc() if title == "Notes")
        assert notes_bookmark == notes_page + 1
        assert str(notes_page + 1) in doc[notes_page].get_text().splitlines()
        spans = [span for page in doc for block in page.get_text("dict")["blocks"]
                 if "lines" in block for line in block["lines"] for span in line["spans"]]
        note = next(s for s in spans if "margin note" in s["text"])
        assert note["size"] >= 9.4 and "Italic" not in note["font"]
        assert any("Newsreader" in s["font"] and s["size"] >= 11 for s in spans)
        assert any("JetBrainsMono" in s["font"] for s in spans)
        full_text = "\n".join(p.get_text() for p in doc)
        assert "(p." in full_text
        assert "$0.05" in full_text and "1,344.5" in full_text
        assert "$0.\n" not in full_text and "1,344.\n" not in full_text
        links = [link for page in doc for link in page.get_links() if "page" in link]
        assert any(link["page"] == len(doc) - 1 for link in links)
        assert any(link["page"] == 0 for link in links)
    flow = subprocess.run([sys.executable, str(ROOT / "scripts/check_pdf_flow.py"),
                           str(source), str(output)], capture_output=True, text=True)
    assert flow.returncode == 0, flow.stdout
    color_report = tmp_path / "links.json"
    subprocess.run([sys.executable, str(ROOT / "scripts/check_colors.py"), "--pdf",
                    str(output), "--json", str(color_report)], check=True, capture_output=True)
    cues = json.loads(color_report.read_text())["links"]
    assert any(item["text"] == "table" and item["underline"] for item in cues["cued"])
    assert any(item["text"] == "Notes" for item in cues["exempt"])


@pytest.mark.skipif(not all(shutil.which(x) for x in ("xelatex", "pandoc")), reason="PDF build tools absent")
def test_reader_landscape_footer(tmp_path, monkeypatch):
    monkeypatch.delenv("NC_PALETTE", raising=False)
    source = tmp_path / "landscape.md"
    output = tmp_path / "landscape.pdf"
    fixture = (ROOT / "fixtures/table-flow-regression.md").read_text()
    source.write_text(fixture.replace("---\n", "---\npalette: riso\nedition: reader\n", 1))
    subprocess.run([str(ROOT / "build-pdf.sh"), "--engine", "xelatex", str(source),
                    str(output)], cwd=ROOT, check=True, capture_output=True, text=True)
    with fitz.open(output) as doc:
        page = next(page for page in doc if page.rect.width > page.rect.height)
        lines = page.get_text().splitlines()
        assert "Next Chapter Table Flow Regression Contents" in lines
        footer = next(span for block in page.get_text("dict")["blocks"] if "lines" in block
                      for line in block["lines"] for span in line["spans"]
                      if "Next Chapter Table Flow Regression" in span["text"])
        assert footer["bbox"][1] > page.rect.height * 0.85
        assert any(link.get("nameddest") == "nccontents" for link in page.get_links())
