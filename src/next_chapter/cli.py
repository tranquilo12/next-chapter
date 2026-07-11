from __future__ import annotations

import subprocess
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]


def _run(script_name: str) -> int:
    script_path = ROOT_DIR / script_name
    if not script_path.is_file():
        print(f"Expected script not found: {script_path}", file=sys.stderr)
        return 1

    completed = subprocess.run(["bash", str(script_path), *sys.argv[1:]], check=False)
    return completed.returncode


def build_main() -> None:
    raise SystemExit(_run("build-pdf.sh"))


def qa_main() -> None:
    raise SystemExit(_run("qa-pdf.sh"))


def lint_main() -> None:
    raise SystemExit(_run("scripts/nc-lint.sh"))


def html_main() -> None:
    raise SystemExit(_run("scripts/build-html.sh"))
