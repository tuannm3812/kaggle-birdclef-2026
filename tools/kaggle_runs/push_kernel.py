"""Push a Kaggle notebook kernel from tracked metadata."""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.kaggle_runs import common


def default_metadata_for_notebook(notebook: str) -> Path:
    """Return the default metadata path for a notebook path."""

    notebook_stem = Path(notebook).stem
    return Path("notebooks/metadata") / notebook_stem / "kernel-metadata.json"


def build_command(metadata_path: Path) -> list[str]:
    """Return the Kaggle CLI command for a metadata file."""

    return ["kaggle", "kernels", "push", "-p", str(metadata_path.parent)]


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("notebook")
    parser.add_argument("--metadata", type=Path, default=None)
    parser.add_argument("--dry-run", action="store_true")
    return parser.parse_args(argv)


def validate_request(notebook: str, metadata: Path | None) -> common.MetadataValidation:
    """Validate metadata and ensure it references the requested notebook."""

    requested_notebook = common.repo_path(notebook)
    metadata_path = (
        metadata if metadata is not None else default_metadata_for_notebook(notebook)
    )
    result = common.validate_metadata(metadata_path)
    if requested_notebook != result.notebook_path.resolve():
        raise ValueError(
            "requested notebook does not match metadata code_file: "
            f"{common.relative_to_repo(requested_notebook)} != "
            f"{common.relative_to_repo(result.notebook_path)}"
        )
    return result


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        result = validate_request(args.notebook, args.metadata)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    relative_metadata = Path(common.relative_to_repo(result.metadata_path))
    command = build_command(relative_metadata)
    if not args.dry_run and shutil.which("kaggle") is None:
        print("error: Kaggle CLI not found on PATH", file=sys.stderr)
        return 2

    print(f"Notebook: {common.relative_to_repo(result.notebook_path)}")
    print(f"Metadata: {relative_metadata.as_posix()}")
    print(f"Kernel: {result.kernel_ref}")
    print(f"Command: {' '.join(command)}")

    if args.dry_run:
        return 0
    try:
        completed = subprocess.run(command, cwd=common.REPO_ROOT, check=False)
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if completed.returncode != 0:
        print(
            f"error: Kaggle CLI failed with exit code {completed.returncode}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
