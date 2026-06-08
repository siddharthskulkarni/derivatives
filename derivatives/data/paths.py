from __future__ import annotations

from datetime import date
from pathlib import Path


def project_data_dir() -> Path:
    return Path(__file__).resolve().parents[2] / "data"


def processed_data_dir() -> Path:
    return project_data_dir() / "processed"


def processed_snapshot_dir(as_of: date) -> Path:
    return processed_data_dir() / as_of.isoformat()
