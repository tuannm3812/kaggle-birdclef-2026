"""Tests for the Kaggle kernel push helper."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from io import StringIO
from pathlib import Path
from unittest.mock import Mock, patch

from tools.kaggle_runs import common
from tools.kaggle_runs import push_kernel


class PushKernelTest(unittest.TestCase):
    def test_default_metadata_for_notebook_uses_notebook_stem(self) -> None:
        self.assertEqual(
            Path("notebooks/metadata/test/kernel-metadata.json"),
            push_kernel.default_metadata_for_notebook("notebooks/test.ipynb"),
        )

    def test_build_command_pushes_metadata_directory(self) -> None:
        self.assertEqual(
            [
                "kaggle",
                "kernels",
                "push",
                "-p",
                "notebooks/metadata/test",
            ],
            push_kernel.build_command(
                Path("notebooks/metadata/test/kernel-metadata.json")
            ),
        )

    def test_dry_run_prints_push_details_without_kaggle_cli(self) -> None:
        with self.temp_repo_root():
            self.write_notebook("notebooks/test.ipynb")
            self.write_metadata(
                Path("notebooks/metadata/test/kernel-metadata.json"),
                code_file="../../test.ipynb",
                kernel_id="tuanmnguyen/test",
            )

            with patch.object(push_kernel.shutil, "which", return_value=None):
                exit_code, stdout, stderr = self.run_cli(
                    "notebooks/test.ipynb",
                    "--dry-run",
                )

        self.assertEqual(0, exit_code)
        self.assertEqual(
            "Notebook: notebooks/test.ipynb\n"
            "Metadata: notebooks/metadata/test/kernel-metadata.json\n"
            "Kernel: tuanmnguyen/test\n"
            "Command: kaggle kernels push -p notebooks/metadata/test\n",
            stdout,
        )
        self.assertEqual("", stderr)

    def test_mismatched_notebook_is_rejected(self) -> None:
        with self.temp_repo_root():
            self.write_notebook("notebooks/requested.ipynb")
            self.write_notebook("notebooks/actual.ipynb")
            self.write_metadata(
                Path("notebooks/metadata/actual/kernel-metadata.json"),
                code_file="../../actual.ipynb",
            )

            exit_code, stdout, stderr = self.run_cli(
                "notebooks/requested.ipynb",
                "--metadata",
                "notebooks/metadata/actual/kernel-metadata.json",
                "--dry-run",
            )

        self.assertEqual(2, exit_code)
        self.assertEqual("", stdout)
        self.assertIn("error: requested notebook does not match", stderr)
        self.assertNotIn("Traceback", stderr)

    def test_missing_kaggle_cli_returns_error_without_traceback(self) -> None:
        with self.temp_repo_root():
            self.write_notebook("notebooks/test.ipynb")
            self.write_metadata(
                Path("notebooks/metadata/test/kernel-metadata.json"),
                code_file="../../test.ipynb",
            )

            with patch.object(push_kernel.shutil, "which", return_value=None):
                exit_code, stdout, stderr = self.run_cli("notebooks/test.ipynb")

        self.assertEqual(2, exit_code)
        self.assertEqual("", stdout)
        self.assertEqual("error: Kaggle CLI not found on PATH\n", stderr)

    def test_kaggle_cli_failure_returns_local_error(self) -> None:
        with self.temp_repo_root() as repo_root:
            self.write_notebook("notebooks/test.ipynb")
            self.write_metadata(
                Path("notebooks/metadata/test/kernel-metadata.json"),
                code_file="../../test.ipynb",
            )
            completed = subprocess_completed(returncode=7)

            with (
                patch.object(push_kernel.shutil, "which", return_value="/bin/kaggle"),
                patch.object(
                    push_kernel.subprocess,
                    "run",
                    return_value=completed,
                ) as run,
            ):
                exit_code, stdout, stderr = self.run_cli("notebooks/test.ipynb")

        self.assertEqual(2, exit_code)
        self.assertIn(
            "Command: kaggle kernels push -p notebooks/metadata/test\n",
            stdout,
        )
        self.assertEqual("error: Kaggle CLI failed with exit code 7\n", stderr)
        run.assert_called_once_with(
            [
                "kaggle",
                "kernels",
                "push",
                "-p",
                "notebooks/metadata/test",
            ],
            cwd=repo_root,
            check=False,
        )

    def test_kaggle_cli_success_returns_zero(self) -> None:
        with self.temp_repo_root():
            self.write_notebook("notebooks/test.ipynb")
            self.write_metadata(
                Path("notebooks/metadata/test/kernel-metadata.json"),
                code_file="../../test.ipynb",
            )
            completed = subprocess_completed(returncode=0)

            with (
                patch.object(push_kernel.shutil, "which", return_value="/bin/kaggle"),
                patch.object(
                    push_kernel.subprocess,
                    "run",
                    return_value=completed,
                ),
            ):
                exit_code, stdout, stderr = self.run_cli("notebooks/test.ipynb")

        self.assertEqual(0, exit_code)
        self.assertIn(
            "Command: kaggle kernels push -p notebooks/metadata/test\n",
            stdout,
        )
        self.assertEqual("", stderr)

    def test_kaggle_cli_execution_error_returns_error_without_traceback(self) -> None:
        with self.temp_repo_root():
            self.write_notebook("notebooks/test.ipynb")
            self.write_metadata(
                Path("notebooks/metadata/test/kernel-metadata.json"),
                code_file="../../test.ipynb",
            )

            with (
                patch.object(push_kernel.shutil, "which", return_value="/bin/kaggle"),
                patch.object(
                    push_kernel.subprocess,
                    "run",
                    side_effect=OSError("exec failed"),
                ),
            ):
                exit_code, stdout, stderr = self.run_cli("notebooks/test.ipynb")

        self.assertEqual(2, exit_code)
        self.assertIn(
            "Command: kaggle kernels push -p notebooks/metadata/test\n",
            stdout,
        )
        self.assertIn("error: exec failed", stderr)
        self.assertNotIn("Traceback", stderr)

    @contextmanager
    def temp_repo_root(self) -> Iterator[Path]:
        temp_dir = tempfile.TemporaryDirectory(dir=common.REPO_ROOT)
        original_repo_root = common.REPO_ROOT
        original_push_common_repo_root = push_kernel.common.REPO_ROOT
        common.REPO_ROOT = Path(temp_dir.name)
        push_kernel.common.REPO_ROOT = common.REPO_ROOT
        try:
            yield common.REPO_ROOT
        finally:
            common.REPO_ROOT = original_repo_root
            push_kernel.common.REPO_ROOT = original_push_common_repo_root
            temp_dir.cleanup()

    def write_notebook(self, path: str) -> None:
        notebook_path = common.repo_path(path)
        notebook_path.parent.mkdir(parents=True, exist_ok=True)
        notebook_path.write_text("{}", encoding="utf-8")

    def write_metadata(
        self,
        path: Path,
        *,
        code_file: str,
        kernel_id: str = "tuanmnguyen/test",
    ) -> None:
        data: dict[str, object] = {
            "id": kernel_id,
            "title": "Test Kernel",
            "code_file": code_file,
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": False,
            "enable_internet": False,
            "dataset_sources": [],
            "model_sources": [],
            "competition_sources": [],
            "kernel_sources": [],
        }
        metadata_path = common.repo_path(path)
        metadata_path.parent.mkdir(parents=True, exist_ok=True)
        metadata_path.write_text(json.dumps(data), encoding="utf-8")

    def run_cli(self, *argv: str) -> tuple[int, str, str]:
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch.object(sys, "argv", ["push_kernel.py", *argv]),
            patch("sys.stdout", stdout),
            patch("sys.stderr", stderr),
        ):
            exit_code = push_kernel.main()
        return exit_code, stdout.getvalue(), stderr.getvalue()


def subprocess_completed(returncode: int) -> Mock:
    completed = Mock()
    completed.returncode = returncode
    return completed


if __name__ == "__main__":
    unittest.main()
