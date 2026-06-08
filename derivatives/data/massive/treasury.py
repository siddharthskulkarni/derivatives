from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from derivatives.data.base import DataSource, parse_date
from derivatives.data.massive._client import MassiveRestClient
from derivatives.data.types import TreasuryYieldCurve, TreasuryYieldPoint

_YIELD_FIELDS = (
    "yield_1_month",
    "yield_3_month",
    "yield_6_month",
    "yield_1_year",
    "yield_2_year",
    "yield_3_year",
    "yield_5_year",
    "yield_7_year",
    "yield_10_year",
    "yield_20_year",
    "yield_30_year",
)


def parse_treasury_yields(payload: dict[str, Any], *, as_of: date) -> TreasuryYieldCurve:
    results = payload.get("results") or []
    points: list[TreasuryYieldPoint] = []
    for row in results:
        row_date = parse_date(row["date"])
        if row_date > as_of:
            continue
        kwargs = {field: _optional_float(row.get(field)) for field in _YIELD_FIELDS}
        points.append(TreasuryYieldPoint(date=row_date, **kwargs))
    points.sort(key=lambda p: p.date)
    if not points:
        raise RuntimeError(f"No treasury yields on or before {as_of}.")
    effective = points[-1].date
    return TreasuryYieldCurve(as_of=effective, points=tuple(points))


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    return float(value)


class MassiveTreasuryYieldsSource(DataSource):
    """U.S. Treasury constant-maturity yields from ``/fed/v1/treasury-yields``."""

    def __init__(
        self,
        *,
        lookback_days: int = 30,
        client: MassiveRestClient | None = None,
    ):
        self.lookback_days = int(lookback_days)
        self.client = client or MassiveRestClient()

    @property
    def name(self) -> str:
        return "massive:treasury_yields"

    def fetch(self, as_of: date | None = None) -> TreasuryYieldCurve:
        target = as_of or date.today()
        start = target - timedelta(days=self.lookback_days)
        payload = self.client.get(
            "/fed/v1/treasury-yields",
            params={
                "date.gte": start.isoformat(),
                "date.lte": target.isoformat(),
                "sort": "date.asc",
                "limit": 50000,
            },
        )
        return parse_treasury_yields(payload, as_of=target)
