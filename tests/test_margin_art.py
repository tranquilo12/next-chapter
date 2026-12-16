"""Reader-edition margin art: the drawings and the margin planner.

The specimens are drawn to the size of each empty margin gap, so the drawing code
must work at any size, close every SVG group it opens, and use only the colours
of the existing plates.
"""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import make_art  # noqa: E402
import make_reader_art as R  # noqa: E402
import plan_margin_art as P  # noqa: E402

PALETTE = {c.lower() for c in make_art.C.values()} | {"none"}


def colours(art):
    from xml.etree import ElementTree as ET
    text = ET.tostring(art.svg).decode()
    return {c.lower() for c in re.findall(r'(?:fill|stroke)="([^"]+)"', text) if not c.startswith("url(")}


@pytest.mark.parametrize("plant", ["pepper", "saffron", "cardamom"])
@pytest.mark.parametrize("h", [100, 150, 230, 340, 460])
@pytest.mark.parametrize("seed", [1, 2, 3, 4])
def test_specimen_fits_any_gap(plant, h, seed):
    art = R.margin_specimen(plant, f"t-{plant}", R.COLUMN, h, seed)
    assert (art.width, art.height) == (R.COLUMN, h)
    assert len(art.stack) == 1, "every SVG group is closed"
    assert colours(art) <= PALETTE, colours(art) - PALETTE
    assert make_art.AWAY == [.6, .8], "the light direction is restored after a mirrored or hung part"


@pytest.mark.parametrize("make", R.FIXED)
def test_fixed_items(make):
    art = make()
    assert art.width == R.COLUMN
    assert len(art.stack) == 1
    assert colours(art) <= PALETTE


def test_committed_reader_art_is_current(tmp_path):
    """pandoc/art/reader holds exactly what make_reader_art.py draws."""
    import fitz
    committed = ROOT / "pandoc" / "art" / "reader"
    built = R.build(tmp_path)
    assert sorted(p.name for p in built) == sorted(p.name for p in committed.glob("*.pdf"))
    for pdf in built:
        new, old = fitz.open(pdf)[0], fitz.open(committed / pdf.name)[0]
        assert new.rect == old.rect
        assert len(new.get_drawings()) == len(old.get_drawings())


def test_sections_follow_part_plants(tmp_path):
    src = tmp_path / "doc.md"
    src.write_text("## Front {.unnumbered}\n\n## One {part=\"Part I\" plant=\"pepper\"}\n\n## Two\n\n"
                   "### Sub\n\n## Three {part=\"Part II\" plant=\"saffron\"}\n\n## Register {.unnumbered}\n")
    assert P.sections(src) == [(None, "Front", None), (1, "One", "pepper"), (2, "Two", "pepper"),
                               (3, "Three", "saffron"), (None, "Register", None)]


def test_column_matches_reader_layout():
    # letter paper: 51 pt side margins, 358 + 20 pt, then the marginnote shift
    assert P.column_x(612) == pytest.approx(436.1)


class FakeRect:
    def __init__(self, x0, y0, x1, y1):
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.width, self.height = x1 - x0, y1 - y0


class FakePage:
    rect = FakeRect(0, 0, 612, 792)

    def __init__(self, blocks):
        self.blocks = blocks

    def get_text(self, kind):
        return [(*b, "text", 0, 0) for b in self.blocks]

    def get_image_info(self):
        return []

    def get_drawings(self):
        return []


def test_gaps_keep_clearance_and_skip_small_space():
    page = FakePage([(440, 100, 560, 150),       # an aside
                     (51, 100, 400, 700),        # body text, outside the margin column
                     (440, 260, 560, 300)])      # a second aside, 110 pt below the first
    x0 = P.column_x(612)
    gaps = P.gaps(page, x0)
    # 150 + 16 .. 260 - 12 is 82 pt (too small); 300 + 16 .. 728 is kept
    assert gaps == [(316.0, P.FOOT)]


def test_record_of_the_reader_report_is_well_formed():
    record = ROOT.parent / "reports/2026-12-02-google-ultra-5x-guide/google-ultra-5x-reader.md.margin-art.json"
    if not record.is_file():
        pytest.skip("the reader report is not checked out next to next-chapter")
    data = json.loads(record.read_text())
    assert data["version"] == P.VERSION
    by_page: dict[int, list[str]] = {}
    for item in data["items"]:
        assert item["h"] >= P.MIN_H and item["w"] == R.COLUMN
        assert P.TOP <= item["y"] and item["y"] + item["h"] <= P.FOOT
        by_page.setdefault(item["page"], []).append(item["plant"])
    for page_no, plants in by_page.items():
        assert len(plants) == len(set(plants)), f"page {page_no} repeats plant(s): {plants}"
