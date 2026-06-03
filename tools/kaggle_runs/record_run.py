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


def parse_args() -> argparse.Namespace:
    """Parse CLI arguments."""

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--date", required=True)
    parser.add_argument("--notebook", required=True)
    parser.add_argument("--status", required=True)
    parser.add_argument("--kaggle-kernel-ref", default="")
    parser.add_argument("--kaggle-version", default="")
    parser.add_argument("--purpose", default="")
    parser.add_argument("--public-score", default="")
    parser.add_argument("--runtime-notes", default="")
    parser.add_argument("--attached-inputs", default="")
    parser.add_argument("--outputs", default="")
    parser.add_argument("--notes", default="")
    parser.add_argument("--update", action="store_true")
    parser.add_argument("--submission-id", default="")
    parser.add_argument("--submission-role", default="")
    parser.add_argument("--submission-protected", action="store_true", default=False)
    parser.add_argument("--artifact-outputs", default="")
    parser.add_argument("--reproduction-notes", default="")
    parser.add_argument("--next-action", default="")
    args = parser.parse_args()

    notebook_path = common.repo_path(args.notebook)
    if not notebook_path.exists():
        parser.error(f"notebook path does not exist: {args.notebook}")
    return args


def main() -> int:
    args = parse_args()
    record_args = RecordArgs(
        run_id=args.run_id,
        date=args.date,
        notebook=args.notebook,
        kaggle_kernel_ref=args.kaggle_kernel_ref,
        kaggle_version=args.kaggle_version,
        purpose=args.purpose,
        status=args.status,
        public_score=args.public_score,
        runtime_notes=args.runtime_notes,
        attached_inputs=args.attached_inputs,
        outputs=args.outputs,
        notes=args.notes,
    )
    upsert_run(record_args, update=args.update)
    print(f"Recorded run {args.run_id}")

    if args.submission_id:
        submission_args = SubmissionArgs(
            submission_id=args.submission_id,
            run_id=args.run_id,
            date=args.date,
            notebook=args.notebook,
            public_score=args.public_score,
            role=args.submission_role,
            is_protected=str(args.submission_protected).lower(),
            attached_inputs=args.attached_inputs,
            artifact_outputs=args.artifact_outputs,
            reproduction_notes=args.reproduction_notes,
            next_action=args.next_action,
        )
        append_submission(submission_args)
        print(f"Recorded submission {args.submission_id}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
