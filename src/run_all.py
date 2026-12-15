"""Run the student-performance pipeline from raw generation through reports."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = (
    "generate_data.py",
    "clean_and_merge.py",
    "make_insert_scripts.py",
    "sqlite_mirror.py",
    "handcheck.py",
    "build_reports.py",
)


def main() -> None:
    """Execute each stage in order and stop on the first failure."""
    for step in STEPS:
        script = ROOT / "src" / step
        print(f"\n=== {step} ===")
        subprocess.run([sys.executable, str(script)], cwd=ROOT, check=True)
    print("\nPipeline finished.")


if __name__ == "__main__":
    main()
