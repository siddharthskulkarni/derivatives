from __future__ import annotations

import os
from pathlib import Path

from datasets.data._env import load_project_dotenv as _load_datasets_dotenv


def load_project_dotenv() -> bool:
    """Load ``derivatives/.env`` when present, else delegate to ``datasets``."""
    try:
        from dotenv import load_dotenv
    except ImportError:
        if _load_derivatives_dotenv_minimal():
            return True
        return _load_datasets_dotenv()

    for directory in Path(__file__).resolve().parents:
        env_path = directory / ".env"
        if env_path.is_file():
            load_dotenv(env_path, override=False)
            return True
        if (directory / "pyproject.toml").is_file() and directory.name == "derivatives":
            break
    return _load_datasets_dotenv()


def _load_derivatives_dotenv_minimal() -> bool:
    for directory in Path(__file__).resolve().parents:
        env_path = directory / ".env"
        if not env_path.is_file():
            if (directory / "pyproject.toml").is_file() and directory.name == "derivatives":
                break
            continue
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip("'").strip('"'))
        return True
    return False
