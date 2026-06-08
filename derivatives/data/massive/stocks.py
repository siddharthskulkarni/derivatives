from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any

from derivatives.data.base import DataSource
from derivatives.data.massive._client import MassiveRestClient
from derivatives.data.types import StockBar, StockHistory


def _ms_to_date(ms: int) -> date:
    return datetime.fromtimestamp(ms / 1000.0, tz=timezone.utc).date()


def parse_stock_aggs(payload: dict[str, Any], *, ticker: str, as_of: date) -> StockHistory:
    results = payload.get("results") or []
    bars: list[StockBar] = []
    for row in results:
        bar_date = _ms_to_date(int(row["t"]))
        if bar_date > as_of:
            continue
        bars.append(
            StockBar(
                date=bar_date,
                open=float(row["o"]),
                high=float(row["h"]),
                low=float(row["l"]),
                close=float(row["c"]),
                volume=float(row.get("v", 0.0)),
            )
        )
    bars.sort(key=lambda b: b.date)
    if not bars:
        raise RuntimeError(f"No stock bars returned for {ticker!r} on or before {as_of}.")
    effective = bars[-1].date
    return StockHistory(ticker=ticker.upper(), as_of=effective, bars=tuple(bars))


class MassiveStockHistorySource(DataSource):
    """Daily OHLCV history from ``/v2/aggs/ticker/{ticker}/range/1/day/...``."""

    def __init__(
        self,
        ticker: str,
        *,
        lookback_days: int = 504,
        client: MassiveRestClient | None = None,
    ):
        self.ticker = ticker.upper()
        self.lookback_days = int(lookback_days)
        self.client = client or MassiveRestClient()

    @property
    def name(self) -> str:
        return f"massive:stock_history:{self.ticker}"

    def fetch(self, as_of: date | None = None) -> StockHistory:
        target = as_of or date.today()
        start = target - timedelta(days=self.lookback_days)
        path = (
            f"/v2/aggs/ticker/{self.ticker}/range/1/day/"
            f"{start.isoformat()}/{target.isoformat()}"
        )
        payload = self.client.get(
            path,
            params={"adjusted": "true", "sort": "asc", "limit": 50000},
        )
        return parse_stock_aggs(payload, ticker=self.ticker, as_of=target)
