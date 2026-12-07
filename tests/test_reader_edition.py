"""Artifact checks for the opt-in untagged reader edition."""
import shutil
import subprocess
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

[The margin note is upright.]{{.aside}} Read the [table](#tbl-example) and the [second section](#second). Run `next-chapter-build`.

### The table

The table gives one value.

| Label | Value |
|---|---:|
| One | 12 |

: Example table {{#tbl-example}}

## Second section {{#second part="Part II — Continue"}}

The next section follows.
'''


@pytest.mark.skipif(not all(shutil.which(x) for x in ("xelatex", "pandoc")), reason="PDF build tools absent")
@pytest.mark.parametrize("palette,paper", [("riso", "letter"), ("saffron", "a4")])
def test_reader_pdf(tmp_path, palette, paper):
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
        assert "1" in first and "2" in doc[-1].get_text()
        spans = [span for page in doc for block in page.get_text("dict")["blocks"]
                 if "lines" in block for line in block["lines"] for span in line["spans"]]
        note = next(s for s in spans if "margin note" in s["text"])
        assert note["size"] >= 9.4 and "Italic" not in note["font"]
        assert any("Newsreader" in s["font"] and s["size"] >= 11 for s in spans)
        assert any("JetBrainsMono" in s["font"] for s in spans)
        links = [link for page in doc for link in page.get_links() if "page" in link]
        assert any(link["page"] == len(doc) - 1 for link in links)
        assert any(link["page"] == 0 for link in links)


@pytest.mark.skipif(not all(shutil.which(x) for x in ("xelatex", "pandoc")), reason="PDF build tools absent")
def test_reader_landscape_footer(tmp_path):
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
