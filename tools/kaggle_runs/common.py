"""Shared helpers for Kaggle run tracking tools."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


REPO_ROOT = Path(__file__).resolve().parents[2]

RUN_COLUMNS = [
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

SUBMISSION_COLUMNS = [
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

REQUIRED_METADATA_FIELDS = [
    "id",
    "title",
    "code_file",
    "language",
    "kernel_type",
    "is_private",
    "enable_gpu",
    "enable_internet",
    "dataset_sources",
    "model_sources",
    "competition_sources",
    "kernel_sources",
]

ACTIVE_NOTEBOOK_METADATA = (
    Path("notebooks/metadata/13_onnx_perch_sed_temporal_residual")
    / "kernel-metadata.json"
)

ACTIVE_NOTEBOOK_REQUIRED_SOURCES = {
    "dataset_sources": {
        "tuckerarrants/bc2026-distilled-sed-public",
        "tuckerarrants/perch-v2-no-dft-onnx",
    },
    "model_sources": {
        "google/bird-vocalization-classifier/tensorflow2/perch_v2_cpu/1",
    },
    "competition_sources": {
        "birdclef-2026",
    },
}

DISALLOWED_SUFFIXES = {
    ".aac",
    ".ckpt",
    ".env",
    ".flac",
    ".m4a",
    ".mp3",
    ".npy",
    ".npz",
    ".ogg",
    ".onnx",
    ".parquet",
    ".pt",
    ".pth",
    ".wav",
    ".zip",
}

DISALLOWED_NAMES = {"kaggle.json"}
DISALLOWED_PARTS = {
    "artifacts",
    "credentials",
    "data",
    "kaggle",
    "local_artifacts",
    "models",
    "outputs",
}


@dataclass(frozen=True)
class MetadataValidation:
    """Result from validating a Kaggle metadata file."""

    metadata_path: Path
    notebook_path: Path
    kernel_ref: str


def repo_path(path: Path | str) -> Path:
    """Return an absolute path inside the repository."""

    candidate = Path(path)
    if not candidate.is_absolute():
        candidate = REPO_ROOT / candidate
    resolved = candidate.resolve()
    try:
        resolved.relative_to(REPO_ROOT)
    except ValueError as exc:
        raise ValueError(f"Path is outside repository: {path}") from exc
    return resolved


def relative_to_repo(path: Path) -> str:
    """Return a POSIX relative path from the repository root."""

    return path.resolve().relative_to(REPO_ROOT).as_posix()


def load_json(path: Path | str) -> dict:
    """Load a JSON object from disk."""

    metadata_path = repo_path(path)
    with metadata_path.open(encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"{metadata_path} must contain a JSON object")
    return data


def validate_metadata(path: Path | str) -> MetadataValidation:
    """Validate Kaggle kernel metadata and its notebook reference."""

    metadata_path = repo_path(path)
    data = load_json(metadata_path)
    missing = [key for key in REQUIRED_METADATA_FIELDS if key not in data]
    if missing:
        raise ValueError(
            f"{relative_to_repo(metadata_path)} missing fields: "
            f"{', '.join(missing)}"
        )
    for key in ("id", "title", "code_file"):
        if not isinstance(data[key], str):
            raise ValueError(f"{key} must be a string")
    for key in ("is_private", "enable_gpu", "enable_internet"):
        if not isinstance(data[key], bool):
            raise ValueError(f"{key} must be a bool")
    if metadata_path.name != "kernel-metadata.json":
        raise ValueError("metadata file must be named kernel-metadata.json")
    if data["language"] != "python":
        raise ValueError("language must be 'python'")
    if data["kernel_type"] != "notebook":
        raise ValueError("kernel_type must be 'notebook'")
    for key in (
        "dataset_sources",
        "model_sources",
        "competition_sources",
        "kernel_sources",
    ):
        validate_source_list(key, data[key])

    code_file_path = Path(data["code_file"])
    if code_file_path.is_absolute():
        raise ValueError("code_file must be relative")

    notebook_path = (metadata_path.parent / code_file_path).resolve()
    notebooks_root = (REPO_ROOT / "notebooks").resolve()
    metadata_root = (notebooks_root / "metadata").resolve()
    if not notebook_path.exists():
        raise ValueError(f"Referenced notebook does not exist: {notebook_path}")
    if notebook_path.suffix != ".ipynb":
        raise ValueError("code_file must reference an .ipynb notebook")
    if not notebook_path.is_relative_to(notebooks_root):
        raise ValueError("code_file must point inside notebooks/")
    if (
        metadata_path.parent.parent != metadata_root
        or metadata_path.parent.name != notebook_path.stem
    ):
        raise ValueError(
            "metadata path must be "
            "notebooks/metadata/<notebook_stem>/kernel-metadata.json"
        )
    validate_active_notebook_sources(metadata_path, data)
    ensure_allowed_tracked_paths([metadata_path, notebook_path])
    return MetadataValidation(
        metadata_path=metadata_path,
        notebook_path=notebook_path,
        kernel_ref=str(data["id"]),
    )


def validate_source_list(key: str, value: object) -> None:
    """Validate a Kaggle metadata source field."""

    if not isinstance(value, list):
        raise ValueError(f"{key} must be a list")
    for index, entry in enumerate(value):
        if not isinstance(entry, str):
            raise ValueError(f"{key}[{index}] must be a string")


def validate_active_notebook_sources(metadata_path: Path, data: dict) -> None:
    """Ensure the active notebook metadata declares every CFG-required input."""

    if metadata_path.resolve().relative_to(REPO_ROOT) != ACTIVE_NOTEBOOK_METADATA:
        return
    missing = []
    for key, required_sources in ACTIVE_NOTEBOOK_REQUIRED_SOURCES.items():
        present_sources = set(data[key])
        for source in sorted(required_sources - present_sources):
            missing.append(f"{key}: {source}")
    if missing:
        raise ValueError(
            "active notebook metadata missing required sources: "
            f"{', '.join(missing)}"
        )


def ensure_allowed_tracked_paths(paths: Iterable[Path | str]) -> None:
    """Reject credential, data, model, and bulky artifact paths."""

    for raw_path in paths:
        path = repo_path(raw_path)
        rel = path.relative_to(REPO_ROOT)
        parts = {part.lower() for part in rel.parts}
        name = path.name.lower()
        suffix = path.suffix.lower()
        if name in DISALLOWED_NAMES:
            raise ValueError(f"Refusing to track credential file: {rel}")
        if suffix in DISALLOWED_SUFFIXES:
            raise ValueError(f"Refusing to track artifact file: {rel}")
        if parts & DISALLOWED_PARTS:
            matched = ", ".join(sorted(parts & DISALLOWED_PARTS))
            raise ValueError(f"Refusing to track ignored path {rel}: {matched}")


def read_csv_rows(path: Path | str, columns: list[str]) -> list[dict[str, str]]:
    """Read CSV rows and verify the header."""

    csv_path = repo_path(path)
    with csv_path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames != columns:
            raise ValueError(
                f"{relative_to_repo(csv_path)} header mismatch: "
                f"{reader.fieldnames}"
            )
        rows = []
        for row in reader:
            line_number = reader.line_num
            if None in row:
                raise ValueError(
                    f"{relative_to_repo(csv_path)} line {line_number}: "
                    "too many fields"
                )
            missing = [column for column in columns if row[column] is None]
            if missing:
                raise ValueError(
                    f"{relative_to_repo(csv_path)} line {line_number}: "
                    f"missing fields: {', '.join(missing)}"
                )
            rows.append({column: row[column] for column in columns})
        return rows


def write_csv_rows(
    path: Path | str, columns: list[str], rows: list[dict[str, str]]
) -> None:
    """Write rows with a stable CSV header."""

    csv_path = repo_path(path)
    expected = set(columns)
    for row in rows:
        extra = set(row) - expected
        if extra:
            extra_columns = ", ".join(sorted(extra))
            raise ValueError(f"Unexpected columns in row: {extra_columns}")

    csv_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = csv_path.with_suffix(csv_path.suffix + ".tmp")
    try:
        with tmp_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            for row in rows:
                writer.writerow({column: row.get(column, "") for column in columns})
        tmp_path.replace(csv_path)
    except Exception:
        tmp_path.unlink(missing_ok=True)
        raise
