"""Record Kaggle notebook runs and submissions."""

from __future__ import annotations

import argparse
import sys
from dataclasses import asdict, dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.kaggle_runs import common


RUNS_PATH = "docs/runs/runs.csv"
SUBMISSIONS_PATH = "docs/runs/submissions.csv"

RUN_ARG_FIELDS = [
    "run_id",
    "date",
    "notebook",
    "kaggle_kernel_ref",
    "kaggle_version",
    "purpose",
    "status",
    "public_score",
    "runtime_notes",
    "attached_inputs",
    "outputs",
    "notes",
]

SUBMISSION_ARG_FIELDS = [
    "submission_id",
    "run_id",
    "date",
    "notebook",
    "public_score",
    "role",
    "is_protected",
    "attached_inputs",
    "artifact_outputs",
    "reproduction_notes",
    "next_action",
]


@dataclass(frozen=True)
class RecordArgs:
    run_id: str
    date: str
    notebook: str
    kaggle_kernel_ref: str
    kaggle_version: str
    purpose: str
    status: str
    public_score: str
    runtime_notes: str
    attached_inputs: str
    outputs: str
    notes: str


@dataclass(frozen=True)
class SubmissionArgs:
    submission_id: str
    run_id: str
    date: str
    notebook: str
    public_score: str
    role: str
    is_protected: str
    attached_inputs: str
    artifact_outputs: str
    reproduction_notes: str
    next_action: str


def upsert_run(args: RecordArgs, update: bool = False) -> None:
    """Append or update a run row by run_id."""

    rows = common.read_csv_rows(RUNS_PATH, common.RUN_COLUMNS)
    row = asdict(args)
    matching_index = next(
        (
            index
            for index, existing in enumerate(rows)
            if existing["run_id"] == args.run_id
        ),
        None,
    )
    if matching_index is None:
        if update:
            raise ValueError(f"Run not found: {args.run_id}")
        rows.append(row)
    else:
        if not update:
            raise ValueError(f"Run already exists: {args.run_id}")
        rows[matching_index] = row
    common.write_csv_rows(RUNS_PATH, common.RUN_COLUMNS, rows)


def append_submission(args: SubmissionArgs) -> None:
    """Append a submission row, rejecting duplicate submission IDs."""

    rows = common.read_csv_rows(SUBMISSIONS_PATH, common.SUBMISSION_COLUMNS)
    if any(row["submission_id"] == args.submission_id for row in rows):
        raise ValueError(f"Submission already exists: {args.submission_id}")
    rows.append(asdict(args))
    common.write_csv_rows(SUBMISSIONS_PATH, common.SUBMISSION_COLUMNS, rows)


def merge_run_update(
    existing_row: dict[str, str],
    args: argparse.Namespace,
) -> dict[str, str]:
    """Return a CLI update row, preserving omitted optional fields."""

    row = dict(existing_row)
    for field in RUN_ARG_FIELDS:
        value = getattr(args, field)
        if value is not None:
            row[field] = value
    return row


def record_from_args(
    args: argparse.Namespace,
    existing: dict[str, str] | None = None,
) -> dict[str, str]:
    """Build a run row from CLI args."""

    if existing is not None:
        return merge_run_update(existing, args)
    return {
        field: "" if getattr(args, field) is None else getattr(args, field)
        for field in RUN_ARG_FIELDS
    }


def submission_from_args(args: argparse.Namespace) -> dict[str, str]:
    """Build a submission row from CLI args."""

    values = {
        field: "" if getattr(args, field) is None else getattr(args, field)
        for field in SUBMISSION_ARG_FIELDS
    }
    values["is_protected"] = "true" if args.is_protected else "false"
    return values


def prepare_cli_rows(
    args: argparse.Namespace,
) -> tuple[
    list[dict[str, str]],
    list[dict[str, str]],
    list[dict[str, str]] | None,
]:
    """Validate CLI operation and prepare ledger rows before writing."""

    notebook_path = common.repo_path(args.notebook)
    if not notebook_path.exists():
        raise ValueError(f"notebook path does not exist: {args.notebook}")

    run_rows = common.read_csv_rows(RUNS_PATH, common.RUN_COLUMNS)
    original_run_rows = [dict(row) for row in run_rows]
    matching_index = next(
        (
            index
            for index, existing in enumerate(run_rows)
            if existing["run_id"] == args.run_id
        ),
        None,
    )
    if matching_index is None:
        if args.update:
            raise ValueError(f"Run not found: {args.run_id}")
        run_rows.append(record_from_args(args))
    else:
        if not args.update:
            raise ValueError(f"Run already exists: {args.run_id}")
        run_rows[matching_index] = record_from_args(
            args,
            existing=run_rows[matching_index],
        )

    submission_rows = None
    if args.submission_id:
        submission_rows = common.read_csv_rows(
            SUBMISSIONS_PATH,
            common.SUBMISSION_COLUMNS,
        )
        if any(row["submission_id"] == args.submission_id for row in submission_rows):
            raise ValueError(f"Submission already exists: {args.submission_id}")
        submission_rows.append(submission_from_args(args))

    return original_run_rows, run_rows, submission_rows


def write_cli_rows(
    original_run_rows: list[dict[str, str]],
    run_rows: list[dict[str, str]],
    submission_rows: list[dict[str, str]] | None,
) -> None:
    """Write prepared CLI rows, rolling back runs if paired submission write fails."""

    common.write_csv_rows(RUNS_PATH, common.RUN_COLUMNS, run_rows)
    if submission_rows is None:
        return
    try:
        common.write_csv_rows(
            SUBMISSIONS_PATH,
            common.SUBMISSION_COLUMNS,
            submission_rows,
        )
    except Exception:
        common.write_csv_rows(RUNS_PATH, common.RUN_COLUMNS, original_run_rows)
        raise


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--date", required=True)
    parser.add_argument("--notebook", required=True)
    parser.add_argument("--status", required=True)
    parser.add_argument("--kaggle-kernel-ref", default=None)
    parser.add_argument("--kaggle-version", default=None)
    parser.add_argument("--purpose", default=None)
    parser.add_argument("--public-score", default=None)
    parser.add_argument("--runtime-notes", default=None)
    parser.add_argument("--attached-inputs", default=None)
    parser.add_argument("--outputs", default=None)
    parser.add_argument("--notes", default=None)
    parser.add_argument("--update", action="store_true")
    parser.add_argument("--submission-id", default=None)
    parser.add_argument("--submission-role", dest="role", default=None)
    parser.add_argument(
        "--submission-protected",
        action="store_true",
        default=None,
        dest="is_protected",
    )
    parser.add_argument("--artifact-outputs", default=None)
    parser.add_argument("--reproduction-notes", default=None)
    parser.add_argument("--next-action", default=None)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        original_run_rows, run_rows, submission_rows = prepare_cli_rows(args)
        write_cli_rows(original_run_rows, run_rows, submission_rows)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"Recorded run {args.run_id}")

    if args.submission_id:
        print(f"Recorded submission {args.submission_id}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
