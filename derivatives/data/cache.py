from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from derivatives.data.base import DataSource


def _default_cache_dir() -> Path:
    raw = os.getenv("DERIVATIVES_DATA_DIR")
    if raw:
        return Path(raw)
    return Path.home() / ".cache" / "derivatives"


class CachedDataSource(DataSource):
    """Wrap a ``DataSource`` with JSON disk cache (registry extended in Phase II)."""

    def __init__(
        self,
        source: DataSource,
        cache_dir: str | Path | None = None,
        max_age_hours: float = 24.0,
    ):
        self.source = source
        self.cache_dir = Path(cache_dir) if cache_dir is not None else _default_cache_dir()
        self.max_age = timedelta(hours=float(max_age_hours))

    @property
    def name(self) -> str:
        return f"cached:{self.source.name}"

    def _cache_path(self, as_of: date | None) -> Path:
        key = as_of.isoformat() if as_of is not None else "latest"
        safe = self.source.name.replace(":", "_")
        return self.cache_dir / safe / f"{key}.json"

    def fetch(self, as_of: date | None = None) -> Any:
        path = self._cache_path(as_of)
        if path.is_file():
            age = datetime.now() - datetime.fromtimestamp(path.stat().st_mtime)
            if age <= self.max_age:
                return json.loads(path.read_text(encoding="utf-8"))

        result = self.source.fetch(as_of=as_of)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(result, default=str, indent=2), encoding="utf-8")
        return result
