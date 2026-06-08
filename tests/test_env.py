from __future__ import annotations

import os
from unittest.mock import patch

from derivatives.data._env import load_project_dotenv


def test_load_project_dotenv_finds_repo_root():
    with patch.dict(os.environ, {}, clear=True):
        loaded = load_project_dotenv()
    assert loaded is True
    assert os.getenv("MASSIVE_API_KEY")
