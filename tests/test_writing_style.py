"""Only the selected digital paper uses the site typography and banner."""
from io import BytesIO
import os
import shutil
import subprocess

import pytest


@pytest.mark.skipif(not shutil.which("pandoc"), reason="Requires Pandoc")
@pytest.mark.parametrize("style,profile,expected", [
    ("", "digital", None),
    ("horizon", "digital", "InstrumentSerif-Regular.ttf"),
    ("index", "digital", "InstrumentSans-Bold.ttf"),
    ("horizon", "print", None),
    ("index", "accessible", None),
    ("unknown", "digital", "Invalid writing style"),
])
def test_writing_style(repo, tmp_path, style, profile, expected):
    source = tmp_path / "article.md"
    source.write_text("---\ntitle: Paper\npalette: riso\ncontents: false\n---\n\nA paragraph.\n")
    result = subprocess.run(
        ["pandoc", str(source), "--standalone", "--to", "latex",
         "--lua-filter", str(repo / "pandoc/metadata.lua")],
        cwd=repo, capture_output=True, text=True,
        env={**os.environ, "NC_WRITING_STYLE": style, "NC_WRITING_SCENE": "", "NC_PROFILE": profile, "NC_PALETTE": ""},
    )
    if style == "unknown":
        assert result.returncode and expected in result.stderr
        return
    assert result.returncode == 0, result.stderr
    assert ("writingTitle" in result.stdout) == bool(expected)
    if expected:
        assert expected in result.stdout.split("% Site article typography")[-1]
        assert ("horizon-sunrise.jpg" in result.stdout) == (style == "horizon")


@pytest.mark.skipif(not all(shutil.which(t) for t in ("pandoc", "xelatex", "gs")), reason="Requires the digital PDF toolchain")
@pytest.mark.parametrize("style", ["horizon", "index"])
def test_writing_pdf_preserves_command(repo, tmp_path, style):
    import pymupdf
    from PIL import Image

    source = tmp_path / "paper.md"
    source.write_text("---\ntitle: A paper\npalette: riso\ncontents: false\n---\n\n"
                      "## Options\n\n### Test `--kv-bits 8`\n\nKeep both hyphens.\n")
    output = tmp_path / "paper.pdf"
    subprocess.run(
        [str(repo / "build-pdf.sh"), "--profile", "digital", "--engine", "xelatex", str(source), str(output)],
        cwd=repo, check=True,
        env={**os.environ, "NC_WRITING_STYLE": style, "NC_WRITING_SCENE": "blue-hour", "NC_PALETTE": ""},
    )
    with pymupdf.open(output) as document:
        assert "Test --kv-bits 8" in document[0].get_text()
        images = document[0].get_images()
        assert bool(images) == (style == "horizon")
        if images:
            # XeLaTeX may remove JPEG metadata. Compare every decoded pixel.
            embedded = BytesIO(document.extract_image(images[0][0])["image"])
            with Image.open(repo / "pandoc/art/horizon-blue-hour.jpg") as scene, Image.open(embedded) as banner:
                assert banner.size == scene.size
                assert banner.tobytes() == scene.tobytes()
