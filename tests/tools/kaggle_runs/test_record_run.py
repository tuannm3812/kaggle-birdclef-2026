"""Tests for Kaggle run recording helpers."""

from __future__ import annotations

import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from tools.kaggle_runs import common
from tools.kaggle_runs import record_run


class RecordRunTest(unittest.TestCase):
    def test_append_run_row(self) -> None:
        with self.temp_repo_root():
            record_run.upsert_run(self.record_args(status="running"))

            rows = common.read_csv_rows(record_run.RUNS_PATH, common.RUN_COLUMNS)

        self.assertEqual(1, len(rows))
        self.assertEqual("run-001", rows[0]["run_id"])
        self.assertEqual("running", rows[0]["status"])

    def test_duplicate_run_id_requires_update_flag(self) -> None:
        with self.temp_repo_root():
            record_run.upsert_run(self.record_args())

            with self.assertRaisesRegex(ValueError, "already exists"):
                record_run.upsert_run(self.record_args())

    def test_update_existing_run(self) -> None:
        with self.temp_repo_root():
            record_run.upsert_run(self.record_args(status="running"))
            record_run.upsert_run(
                self.record_args(status="complete", public_score="0.894"),
                update=True,
            )

            rows = common.read_csv_rows(record_run.RUNS_PATH, common.RUN_COLUMNS)

        self.assertEqual(1, len(rows))
        self.assertEqual("complete", rows[0]["status"])
        self.assertEqual("0.894", rows[0]["public_score"])

    def test_update_missing_run_id_is_rejected(self) -> None:
        with self.temp_repo_root():
            with self.assertRaisesRegex(ValueError, "not found"):
                record_run.upsert_run(self.record_args(), update=True)

    def test_append_submission_row(self) -> None:
        with self.temp_repo_root():
            record_run.append_submission(self.submission_args(role="leaderboard"))

            rows = common.read_csv_rows(
                record_run.SUBMISSIONS_PATH,
                common.SUBMISSION_COLUMNS,
            )

        self.assertEqual(1, len(rows))
        self.assertEqual("sub-001", rows[0]["submission_id"])
        self.assertEqual("run-001", rows[0]["run_id"])
        self.assertEqual("leaderboard", rows[0]["role"])

    def test_duplicate_submission_id_is_rejected(self) -> None:
        with self.temp_repo_root():
            record_run.append_submission(self.submission_args())

            with self.assertRaisesRegex(ValueError, "already exists"):
                record_run.append_submission(self.submission_args())

    @contextmanager
    def temp_repo_root(self) -> Iterator[Path]:
        temp_dir = tempfile.TemporaryDirectory(dir=common.REPO_ROOT)
        original_common_repo_root = common.REPO_ROOT
        original_record_run_repo_root = record_run.common.REPO_ROOT
        common.REPO_ROOT = Path(temp_dir.name)
        record_run.common.REPO_ROOT = common.REPO_ROOT
        try:
            common.write_csv_rows(record_run.RUNS_PATH, common.RUN_COLUMNS, [])
            common.write_csv_rows(
                record_run.SUBMISSIONS_PATH,
                common.SUBMISSION_COLUMNS,
                [],
            )
            yield common.REPO_ROOT
        finally:
            common.REPO_ROOT = original_common_repo_root
            record_run.common.REPO_ROOT = original_record_run_repo_root
            temp_dir.cleanup()

    def record_args(
        self,
        *,
        status: str = "queued",
        public_score: str = "",
    ) -> record_run.RecordArgs:
        return record_run.RecordArgs(
            run_id="run-001",
            date="2026-06-03",
            notebook="notebooks/13_onnx_perch_sed_temporal_residual.ipynb",
            kaggle_kernel_ref="tuanmnguyen/test",
            kaggle_version="1",
            purpose="smoke test",
            status=status,
            public_score=public_score,
            runtime_notes="",
            attached_inputs="",
            outputs="submission.csv",
            notes="",
        )

    def submission_args(self, *, role: str = "candidate") -> record_run.SubmissionArgs:
        return record_run.SubmissionArgs(
            submission_id="sub-001",
            run_id="run-001",
            date="2026-06-03",
            notebook="notebooks/13_onnx_perch_sed_temporal_residual.ipynb",
            public_score="0.894",
            role=role,
            is_protected="false",
            attached_inputs="",
            artifact_outputs="submission.csv",
            reproduction_notes="",
            next_action="compare",
        )


if __name__ == "__main__":
    unittest.main()
