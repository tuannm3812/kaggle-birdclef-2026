"""Tests for Kaggle metadata validation helpers and CLI."""

from __future__ import annotations

import json
import tempfile
import unittest
from collections.abc import Iterator
from contextlib import contextmanager, redirect_stderr
from io import StringIO
from pathlib import Path

from tools.kaggle_runs import common
from tools.kaggle_runs import validate_metadata as validate_metadata_cli


class ValidateMetadataTest(unittest.TestCase):
    def test_valid_metadata_returns_notebook_and_kernel_ref(self) -> None:
        metadata = common.load_json(
            "notebooks/metadata/13_onnx_perch_sed_temporal_residual/"
            "kernel-metadata.json"
        )

        self.assertEqual(["birdclef-2026"], metadata["competition_sources"])
        self.assertEqual(
            {
                "tuckerarrants/bc2026-distilled-sed-public",
                "tuckerarrants/perch-v2-no-dft-onnx",
            },
            set(metadata["dataset_sources"]),
        )
        self.assertEqual(
            [
                "google/bird-vocalization-classifier/tensorflow2/"
                "perch_v2_cpu/1"
            ],
            metadata["model_sources"],
        )

        result = common.validate_metadata(
            "notebooks/metadata/13_onnx_perch_sed_temporal_residual/"
            "kernel-metadata.json"
        )

        self.assertEqual(
            "tuanmnguyen/birdclef-2026-onnx-perch-sed-temporal-residual",
            result.kernel_ref,
        )
        self.assertEqual(
            "13_onnx_perch_sed_temporal_residual.ipynb",
            result.notebook_path.name,
        )

    def test_missing_required_field_is_rejected(self) -> None:
        with self.temp_repo_root() as repo_root:
            metadata_path = repo_root / "notebooks/metadata/test/kernel-metadata.json"
            notebook_path = repo_root / "notebooks/test.ipynb"
            self.write_metadata(metadata_path, code_file="../../test.ipynb", id=None)
            notebook_path.parent.mkdir(parents=True, exist_ok=True)
            notebook_path.write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "missing fields: id"):
                common.validate_metadata(metadata_path)

    def test_notebook_outside_notebooks_is_rejected(self) -> None:
        with self.temp_repo_root() as repo_root:
            metadata_path = repo_root / "notebooks/metadata/test/kernel-metadata.json"
            notebook_path = repo_root / "outside.ipynb"
            self.write_metadata(metadata_path, code_file="../../../outside.ipynb")
            notebook_path.write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "inside notebooks"):
                common.validate_metadata(metadata_path)

    def test_disallowed_artifact_path_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "artifact file"):
            common.ensure_allowed_tracked_paths(["models/model.onnx"])

    def test_metadata_filename_contract_is_rejected(self) -> None:
        with self.temp_repo_root() as repo_root:
            metadata_path = repo_root / "notebooks/metadata/test/not-kernel.json"
            notebook_path = repo_root / "notebooks/test.ipynb"
            self.write_metadata(metadata_path, code_file="../../test.ipynb")
            notebook_path.parent.mkdir(parents=True, exist_ok=True)
            notebook_path.write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(ValueError, "kernel-metadata.json"):
                common.validate_metadata(metadata_path)

    def test_non_string_source_entry_is_rejected(self) -> None:
        with self.temp_repo_root() as repo_root:
            metadata_path = repo_root / "notebooks/metadata/test/kernel-metadata.json"
            notebook_path = repo_root / "notebooks/test.ipynb"
            self.write_metadata(
                metadata_path,
                code_file="../../test.ipynb",
                model_sources=[123],
            )
            notebook_path.parent.mkdir(parents=True, exist_ok=True)
            notebook_path.write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(
                ValueError,
                r"model_sources\[0\] must be a string",
            ):
                common.validate_metadata(metadata_path)

    def test_active_metadata_missing_required_source_is_rejected(self) -> None:
        with self.temp_repo_root() as repo_root:
            metadata_path = (
                repo_root
                / "notebooks/metadata/13_onnx_perch_sed_temporal_residual/"
                "kernel-metadata.json"
            )
            notebook_path = (
                repo_root / "notebooks/13_onnx_perch_sed_temporal_residual.ipynb"
            )
            self.write_metadata(
                metadata_path,
                code_file="../../13_onnx_perch_sed_temporal_residual.ipynb",
                dataset_sources=["tuckerarrants/bc2026-distilled-sed-public"],
                model_sources=[
                    "google/bird-vocalization-classifier/tensorflow2/"
                    "perch_v2_cpu/1"
                ],
                competition_sources=["birdclef-2026"],
            )
            notebook_path.parent.mkdir(parents=True, exist_ok=True)
            notebook_path.write_text("{}", encoding="utf-8")

            with self.assertRaisesRegex(
                ValueError,
                "dataset_sources: tuckerarrants/perch-v2-no-dft-onnx",
            ):
                common.validate_metadata(metadata_path)

    def test_cli_validation_error_returns_exit_2_without_traceback(self) -> None:
        stderr = StringIO()

        with redirect_stderr(stderr):
            exit_code = validate_metadata_cli.main(["../outside.json"])

        self.assertEqual(2, exit_code)
        self.assertIn(
            "error: Path is outside repository: ../outside.json",
            stderr.getvalue(),
        )
        self.assertNotIn("Traceback", stderr.getvalue())

    @contextmanager
    def temp_repo_root(self) -> Iterator[Path]:
        temp_dir = tempfile.TemporaryDirectory(dir=common.REPO_ROOT)
        original_repo_root = common.REPO_ROOT
        common.REPO_ROOT = Path(temp_dir.name)
        try:
            yield common.REPO_ROOT
        finally:
            common.REPO_ROOT = original_repo_root
            temp_dir.cleanup()

    def write_metadata(
        self,
        path: Path,
        *,
        code_file: str,
        id: str | None = "tuanmnguyen/test",
        dataset_sources: list[object] | None = None,
        model_sources: list[object] | None = None,
        competition_sources: list[object] | None = None,
    ) -> None:
        data: dict[str, object] = {
            "id": id,
            "title": "Test Kernel",
            "code_file": code_file,
            "language": "python",
            "kernel_type": "notebook",
            "is_private": True,
            "enable_gpu": False,
            "enable_internet": False,
            "dataset_sources": dataset_sources or [],
            "model_sources": model_sources or [],
            "competition_sources": competition_sources or [],
            "kernel_sources": [],
        }
        if id is None:
            del data["id"]
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data), encoding="utf-8")


if __name__ == "__main__":
    unittest.main()
