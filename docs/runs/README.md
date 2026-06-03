# Kaggle Run Tracker

This folder records Kaggle notebook executions and preserved leaderboard
submissions for the BirdCLEF+ 2026 project.

The notebooks remain the executable source of truth. These records make Kaggle
runs reproducible without tracking audio, model weights, ONNX files, credentials,
or local Kaggle working directories.

## Files

| File | Purpose |
|---|---|
| `runs.csv` | One row per Kaggle notebook execution attempt |
| `submissions.csv` | One row per meaningful leaderboard result |

## Workflow

1. Update the active notebook.
2. Validate its metadata with `tools/kaggle_runs/validate_metadata.py`.
3. Push it with `tools/kaggle_runs/push_kernel.py`.
4. Record the pushed run with `tools/kaggle_runs/record_run.py`.
5. After Kaggle finishes, update the same `run_id` with score, status, runtime,
   outputs, and notes.
6. Promote meaningful leaderboard results into `submissions.csv`.

## Artifact Policy

Track lightweight records only. Do not commit:

- `kaggle.json`
- Raw audio or Kaggle datasets
- Model weights or checkpoints
- ONNX files
- NumPy arrays
- Compressed artifact archives
- Local Kaggle working directories
