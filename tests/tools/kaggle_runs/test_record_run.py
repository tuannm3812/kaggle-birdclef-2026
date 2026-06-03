"""Tests for Kaggle run recording helpers."""

from __future__ import annotations

import tempfile
import sys
import unittest
from io import StringIO
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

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

    def test_cli_update_preserves_omitted_optional_run_fields(self) -> None:
        with self.temp_repo_root():
            self.write_notebook()
            record_run.upsert_run(
                self.record_args(
                    purpose="preserve purpose",
                    outputs="preserve outputs",
                    notes="preserve notes",
                )
            )

            exit_code, stdout, stderr = self.run_cli(
                "--run-id",
                "run-001",
                "--date",
                "2026-06-03",
                "--notebook",
                "notebooks/13_onnx_perch_sed_temporal_residual.ipynb",
                "--status",
                "complete",
                "--public-score",
                "0.894",
                "--update",
            )

            rows = common.read_csv_rows(record_run.RUNS_PATH, common.RUN_COLUMNS)

        self.assertEqual(0, exit_code)
        self.assertEqual("Recorded run run-001\n", stdout)
        self.assertEqual("", stderr)
        self.assertEqual("complete", rows[0]["status"])
        self.assertEqual("0.894", rows[0]["public_score"])
        self.assertEqual("preserve purpose", rows[0]["purpose"])
        self.assertEqual("preserve outputs", rows[0]["outputs"])
        self.assertEqual("preserve notes", rows[0]["notes"])

    def test_cli_duplicate_submission_does_not_update_run_row(self) -> None:
        with self.temp_repo_root():
            self.write_notebook()
            record_run.upsert_run(self.record_args(status="running"))
            record_run.append_submission(self.submission_args())

            exit_code, stdout, stderr = self.run_cli(
                "--run-id",
                "run-001",
                "--date",
                "2026-06-03",
                "--notebook",
                "notebooks/13_onnx_perch_sed_temporal_residual.ipynb",
                "--status",
                "complete",
                "--public-score",
                "0.894",
                "--update",
                "--submission-id",
                "sub-001",
            )

            run_rows = common.read_csv_rows(record_run.RUNS_PATH, common.RUN_COLUMNS)
            submission_rows = common.read_csv_rows(
                record_run.SUBMISSIONS_PATH,
                common.SUBMISSION_COLUMNS,
            )

        self.assertEqual(2, exit_code)
        self.assertEqual("", stdout)
        self.assertIn("error: Submission already exists: sub-001", stderr)
        self.assertNotIn("Traceback", stderr)
        self.assertEqual("running", run_rows[0]["status"])
        self.assertEqual("", run_rows[0]["public_score"])
        self.assertEqual(1, len(submission_rows))

    def test_cli_submission_write_failure_rolls_back_run_row(self) -> None:
        with self.temp_repo_root():
            self.write_notebook()
            record_run.upsert_run(self.record_args(status="running"))
            original_write_csv_rows = common.write_csv_rows

            def write_with_submission_failure(path, columns, rows):
                if path == record_run.SUBMISSIONS_PATH:
                    raise OSError("submission write failed")
                original_write_csv_rows(path, columns, rows)

            with patch.object(
                record_run.common,
                "write_csv_rows",
                side_effect=write_with_submission_failure,
            ):
                exit_code, stdout, stderr = self.run_cli(
                    "--run-id",
                    "run-001",
                    "--date",
                    "2026-06-03",
                    "--notebook",
                    "notebooks/13_onnx_perch_sed_temporal_residual.ipynb",
                    "--status",
                    "complete",
                    "--public-score",
                    "0.894",
                    "--update",
                    "--submission-id",
                    "sub-002",
                )

            run_rows = common.read_csv_rows(record_run.RUNS_PATH, common.RUN_COLUMNS)
            submission_rows = common.read_csv_rows(
                record_run.SUBMISSIONS_PATH,
                common.SUBMISSION_COLUMNS,
            )

        self.assertEqual(2, exit_code)
        self.assertEqual("", stdout)
        self.assertIn("error: submission write failed", stderr)
        self.assertNotIn("Traceback", stderr)
        self.assertEqual("running", run_rows[0]["status"])
        self.assertEqual("", run_rows[0]["public_score"])
        self.assertEqual([], submission_rows)

    def test_cli_duplicate_run_returns_error_without_traceback(self) -> None:
        with self.temp_repo_root():
            self.write_notebook()
            record_run.upsert_run(self.record_args())

            exit_code, stdout, stderr = self.run_cli(
                "--run-id",
                "run-001",
                "--date",
                "2026-06-03",
                "--notebook",
                "notebooks/13_onnx_perch_sed_temporal_residual.ipynb",
                "--status",
                "queued",
            )

        self.assertEqual(2, exit_code)
        self.assertEqual("", stdout)
        self.assertIn("error: Run already exists: run-001", stderr)
        self.assertNotIn("Traceback", stderr)

    def test_cli_missing_update_run_returns_error_without_traceback(self) -> None:
        with self.temp_repo_root():
            self.write_notebook()

            exit_code, stdout, stderr = self.run_cli(
                "--run-id",
                "run-001",
                "--date",
                "2026-06-03",
                "--notebook",
                "notebooks/13_onnx_perch_sed_temporal_residual.ipynb",
                "--status",
                "queued",
                "--update",
            )

        self.assertEqual(2, exit_code)
        self.assertEqual("", stdout)
        self.assertIn("error: Run not found: run-001", stderr)
        self.assertNotIn("Traceback", stderr)

    def test_cli_outside_notebook_path_returns_error_without_traceback(self) -> None:
        with self.temp_repo_root():
            exit_code, stdout, stderr = self.run_cli(
                "--run-id",
                "run-001",
                "--date",
                "2026-06-03",
                "--notebook",
                "../outside.ipynb",
                "--status",
                "queued",
            )

        self.assertEqual(2, exit_code)
        self.assertEqual("", stdout)
        self.assertIn("error: Path is outside repository", stderr)
        self.assertNotIn("Traceback", stderr)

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
        purpose: str = "smoke test",
        outputs: str = "submission.csv",
        notes: str = "",
    ) -> record_run.RecordArgs:
        return record_run.RecordArgs(
            run_id="run-001",
            date="2026-06-03",
            notebook="notebooks/13_onnx_perch_sed_temporal_residual.ipynb",
            kaggle_kernel_ref="tuanmnguyen/test",
            kaggle_version="1",
            purpose=purpose,
            status=status,
            public_score=public_score,
            runtime_notes="",
            attached_inputs="",
            outputs=outputs,
            notes=notes,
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

    def write_notebook(self) -> None:
        path = common.repo_path("notebooks/13_onnx_perch_sed_temporal_residual.ipynb")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("{}", encoding="utf-8")

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch.object(sys, "argv", ["record_run.py", *argv]),
            patch("sys.stdout", stdout),
            patch("sys.stderr", stderr),
        ):
            exit_code = record_run.main()
        return exit_code, stdout.getvalue(), stderr.getvalue()


if __name__ == "__main__":
    unittest.main()
