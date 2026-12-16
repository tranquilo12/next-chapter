"""Command-line entrypoints for Next Chapter."""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

from next_chapter import __version__

ROOT_DIR = Path(__file__).resolve().parents[2]

PALETTE_INFO = [
    ("default", "Warm charcoal & paprika ink, Libertinus serif/sans, full title page"),
    ("conservative", "Muted slate & navy ink, understated executive report chrome"),
    ("ledger-leaf", "Warm book stock, deep green/copper inks, optional botanical vector art"),
    ("saffron", "Tufte editorial wide-margin layout with Newsreader & crimson accent"),
    ("riso", "Two-ink editorial print palette with full-row headings & semantic spans"),
]

WRITING_STYLES = [
    ("horizon", "Panoramic photo header + Instrument Serif (scenes: sunrise, ember, blue-hour, mountain-mist)"),
    ("index", "Swiss editorial header with Instrument Sans Bold + square mark"),
]

PROFILES = [
    ("compatibility", "Minimal local build (Tectonic/XeLaTeX); font fallbacks allowed"),
    ("digital", "Delivery build; enforces embedded fonts + Ghostscript diagram flattening"),
    ("print", "Print-safe monochrome links and restrained grayscale inks"),
    ("accessible", "Tagged PDF/UA-2 build (LuaLaTeX only); validate with veraPDF"),
]

HELP_TEXT = f"""Next Chapter {__version__} — Publication-grade Markdown-to-PDF & HTML5 toolkit

Usage:
  next-chapter <command> [options]

Commands:
  build     Compile Markdown to PDF (wraps build-pdf.sh)
  html      Compile Markdown to a self-contained HTML5 preview (wraps scripts/build-html.sh)
  lint      Lint Semantic Markdown AST & style rules (wraps scripts/nc-lint.sh)
  qa        Run automated PDF QA gates (wraps qa-pdf.sh)
  tokens    Regenerate or verify design tokens (--check)
  palettes  List available palettes, writing styles, and PDF profiles
  init      Scaffold a starter Markdown document at a target path

Options:
  -h, --help     Show this help message
  -V, --version  Show version

Direct command aliases:
  next-chapter-build | next-chapter-html | next-chapter-lint | next-chapter-qa

Examples:
  next-chapter init my-report.md --palette riso
  next-chapter lint my-report.md
  next-chapter build --profile digital my-report.md build/my-report.pdf
  next-chapter html --check my-report.md build/my-report.html
  next-chapter qa build/my-report.md
"""


def _run_bash(script_name: str, args: list[str]) -> int:
    script_path = ROOT_DIR / script_name
    if not script_path.is_file():
        print(f"Expected script not found: {script_path}", file=sys.stderr)
        return 1
    completed = subprocess.run(["bash", str(script_path), *args], check=False)
    return completed.returncode


def _run_python(script_name: str, args: list[str]) -> int:
    script_path = ROOT_DIR / script_name
    if not script_path.is_file():
        print(f"Expected script not found: {script_path}", file=sys.stderr)
        return 1
    completed = subprocess.run([sys.executable, str(script_path), *args], check=False)
    return completed.returncode


def _print_palettes() -> int:
    print("Palettes (--palette / front-matter `palette:`):")
    for name, desc in PALETTE_INFO:
        print(f"  {name:<14} {desc}")
    print("\nDigital paper writing styles (NC_WRITING_STYLE with `palette: riso`, `contents: false`):")
    for name, desc in WRITING_STYLES:
        print(f"  {name:<14} {desc}")
    print("\nBuild profiles (--profile):")
    for name, desc in PROFILES:
        print(f"  {name:<14} {desc}")
    return 0


def _cmd_init(args: list[str]) -> int:
    palette = "default"
    edition = ""
    target: Path | None = None
    i = 0
    while i < len(args):
        arg = args[i]
        if arg in ("-h", "--help"):
            print("Usage: next-chapter init <output.md> [--palette NAME] [--edition reader]")
            return 0
        if arg == "--palette" and i + 1 < len(args):
            palette = args[i + 1]
            i += 2
        elif arg.startswith("--palette="):
            palette = arg.split("=", 1)[1]
            i += 1
        elif arg == "--edition" and i + 1 < len(args):
            edition = args[i + 1]
            i += 2
        elif arg.startswith("--edition="):
            edition = arg.split("=", 1)[1]
            i += 1
        elif arg.startswith("-"):
            print(f"Unknown option for init: {arg}", file=sys.stderr)
            return 2
        else:
            target = Path(arg)
            i += 1

    if target is None:
        print("Usage: next-chapter init <output.md> [--palette NAME] [--edition reader]", file=sys.stderr)
        return 2

    valid_palettes = {name for name, _ in PALETTE_INFO}
    if palette not in valid_palettes:
        print(f"Unknown palette '{palette}'. Choose from: {', '.join(sorted(valid_palettes))}", file=sys.stderr)
        return 2

    if target.exists():
        print(f"Refusing to overwrite existing file: {target}", file=sys.stderr)
        return 1

    starter = ROOT_DIR / "templates" / "starter.md"
    text = starter.read_text(encoding="utf-8")
    text = text.replace(
        '# palette: "default"  # default | conservative | ledger-leaf | saffron | riso',
        f'palette: "{palette}"',
    )
    if edition:
        text = text.replace(
            '# edition: "reader"   # optional compact editorial edition (with saffron or riso)',
            f'edition: "{edition}"',
        )
    # Copy sample diagram assets alongside the scaffolded document so it builds anywhere.
    target.parent.mkdir(parents=True, exist_ok=True)
    asset_dst = target.parent / "diagram-assets"
    asset_dst.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "svg"):
        src = ROOT_DIR / "fixtures" / "diagram-assets" / f"pipeline-architecture.{ext}"
        if src.is_file():
            shutil.copy2(src, asset_dst / src.name)
    text = text.replace(
        "../fixtures/diagram-assets/pipeline-architecture.pdf",
        "diagram-assets/pipeline-architecture.pdf",
    )
    target.write_text(text, encoding="utf-8")
    print(f"Created {target} (palette: {palette}) with sample diagram assets in {asset_dst}")
    print(f"Next steps:\n  next-chapter lint {target}\n  next-chapter build {target}")
    return 0


def main(argv: list[str] | None = None) -> None:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help"):
        print(HELP_TEXT.rstrip())
        raise SystemExit(0)
    if args[0] in ("-V", "--version"):
        print(f"next-chapter {__version__}")
        raise SystemExit(0)

    cmd, rest = args[0], args[1:]
    if cmd == "build":
        raise SystemExit(_run_bash("build-pdf.sh", rest))
    if cmd == "html":
        raise SystemExit(_run_bash("scripts/build-html.sh", rest))
    if cmd == "lint":
        raise SystemExit(_run_bash("scripts/nc-lint.sh", rest))
    if cmd == "qa":
        raise SystemExit(_run_bash("qa-pdf.sh", rest))
    if cmd == "tokens":
        raise SystemExit(_run_python("scripts/gen_tokens.py", rest))
    if cmd == "palettes":
        raise SystemExit(_print_palettes())
    if cmd == "init":
        raise SystemExit(_cmd_init(rest))

    print(f"Unknown command: {cmd}\nRun `next-chapter --help` for usage.", file=sys.stderr)
    raise SystemExit(2)


def build_main() -> None:
    raise SystemExit(_run_bash("build-pdf.sh", sys.argv[1:]))


def qa_main() -> None:
    raise SystemExit(_run_bash("qa-pdf.sh", sys.argv[1:]))


def lint_main() -> None:
    raise SystemExit(_run_bash("scripts/nc-lint.sh", sys.argv[1:]))


def html_main() -> None:
    raise SystemExit(_run_bash("scripts/build-html.sh", sys.argv[1:]))
