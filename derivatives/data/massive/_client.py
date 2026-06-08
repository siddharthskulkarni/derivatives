from __future__ import annotations

import os
import time
from typing import Any
from urllib.parse import urljoin

from derivatives.data._env import load_project_dotenv
from derivatives.data.base import require_requests

_dotenv_loaded = False


def _ensure_dotenv() -> None:
    global _dotenv_loaded
    if not _dotenv_loaded:
        load_project_dotenv()
        _dotenv_loaded = True


class RateLimiter:
    """Enforce a minimum interval between API calls (free tier: 5/min)."""

    def __init__(self, calls_per_minute: float = 5.0):
        if calls_per_minute <= 0:
            raise ValueError("calls_per_minute must be positive.")
        self.min_interval = 60.0 / float(calls_per_minute)
        self._last_call = 0.0

    def wait(self) -> None:
        now = time.monotonic()
        elapsed = now - self._last_call
        if self._last_call > 0 and elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)
        self._last_call = time.monotonic()


class MassiveRestClient:
    """
    Thin REST client for Massive.com (formerly Polygon.io).

    Uses raw ``requests`` with explicit rate limiting — avoids SDK auto-pagination
    that can exhaust the free-tier 5 calls/min quota.
    """

    BASE_URL = "https://api.massive.com"

    def __init__(
        self,
        api_key: str | None = None,
        *,
        calls_per_minute: float = 5.0,
        timeout_s: float = 30.0,
        max_retries: int = 3,
    ):
        _ensure_dotenv()
        self.api_key = api_key or os.getenv("MASSIVE_API_KEY")
        self.timeout_s = float(timeout_s)
        self.max_retries = int(max_retries)
        self.rate_limiter = RateLimiter(calls_per_minute=calls_per_minute)

    def get(self, path_or_url: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        if not self.api_key:
            raise ValueError("Missing Massive API key; set MASSIVE_API_KEY or pass api_key=...")

        requests = require_requests()
        if path_or_url.startswith("http://") or path_or_url.startswith("https://"):
            url = path_or_url
            query = dict(params or {})
        else:
            url = urljoin(self.BASE_URL + "/", path_or_url.lstrip("/"))
            query = dict(params or {})
        query.setdefault("apiKey", self.api_key)

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            self.rate_limiter.wait()
            resp = requests.get(url, params=query, timeout=self.timeout_s)
            if resp.status_code == 429:
                backoff = min(60.0, 12.0 * (2**attempt))
                time.sleep(backoff)
                last_error = RuntimeError("Massive API rate limit (429).")
                continue
            resp.raise_for_status()
            payload = resp.json()
            if payload.get("status") not in (None, "OK", "DELAYED"):
                raise RuntimeError(f"Massive API error status: {payload.get('status')!r}")
            return payload

        raise RuntimeError("Massive API rate limit exceeded after retries.") from last_error
