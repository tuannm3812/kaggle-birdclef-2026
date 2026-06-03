"""Validate Kaggle kernel metadata."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.kaggle_runs.common import relative_to_repo, validate_metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("metadata_path", type=Path)
    args = parser.parse_args(argv)

    try:
        result = validate_metadata(args.metadata_path)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"Metadata: {relative_to_repo(result.metadata_path)}")
    print(f"Notebook: {relative_to_repo(result.notebook_path)}")
    print(f"Kernel: {result.kernel_ref}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
