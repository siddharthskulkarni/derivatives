from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

ContractType = Literal["call", "put"]


@dataclass(frozen=True)
class StockBar:
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float


@dataclass(frozen=True)
class StockHistory:
    ticker: str
    as_of: date
    bars: tuple[StockBar, ...]

    def spot(self) -> float:
        if not self.bars:
            raise RuntimeError("StockHistory has no bars.")
        return self.bars[-1].close

    def to_pandas(self):
        try:
            import pandas as pd
        except ImportError as e:  # pragma: no cover
            raise ImportError("pandas is required (install derivatives[data]).") from e
        return pd.DataFrame(
            {
                "date": [b.date for b in self.bars],
                "open": [b.open for b in self.bars],
                "high": [b.high for b in self.bars],
                "low": [b.low for b in self.bars],
                "close": [b.close for b in self.bars],
                "volume": [b.volume for b in self.bars],
            }
        ).set_index("date")


@dataclass(frozen=True)
class TreasuryYieldPoint:
    date: date
    yield_1_month: float | None = None
    yield_3_month: float | None = None
    yield_6_month: float | None = None
    yield_1_year: float | None = None
    yield_2_year: float | None = None
    yield_3_year: float | None = None
    yield_5_year: float | None = None
    yield_7_year: float | None = None
    yield_10_year: float | None = None
    yield_20_year: float | None = None
    yield_30_year: float | None = None

    def as_decimal_dict(self) -> dict[float, float]:
        """Map tenor in years to decimal yield (API values are percent)."""
        mapping: list[tuple[float, float | None]] = [
            (1 / 12, self.yield_1_month),
            (0.25, self.yield_3_month),
            (0.5, self.yield_6_month),
            (1.0, self.yield_1_year),
            (2.0, self.yield_2_year),
            (3.0, self.yield_3_year),
            (5.0, self.yield_5_year),
            (7.0, self.yield_7_year),
            (10.0, self.yield_10_year),
            (20.0, self.yield_20_year),
            (30.0, self.yield_30_year),
        ]
        return {tenor: value / 100.0 for tenor, value in mapping if value is not None}


@dataclass(frozen=True)
class TreasuryYieldCurve:
    as_of: date
    points: tuple[TreasuryYieldPoint, ...]

    def latest_point(self) -> TreasuryYieldPoint:
        if not self.points:
            raise RuntimeError("TreasuryYieldCurve has no points.")
        return self.points[-1]


@dataclass(frozen=True)
class OptionContract:
    ticker: str
    underlying: str
    strike: float
    expiration: date
    contract_type: ContractType
    shares_per_contract: float = 100.0


@dataclass(frozen=True)
class OptionQuote:
    contract: OptionContract
    as_of: date
    close: float
    volume: float | None = None
    vwap: float | None = None


@dataclass(frozen=True)
class OptionChain:
    underlying: str
    as_of: date
    spot: float
    contracts: tuple[OptionContract, ...]
    quotes: tuple[OptionQuote, ...]

    def to_pandas(self):
        try:
            import pandas as pd
        except ImportError as e:  # pragma: no cover
            raise ImportError("pandas is required (install derivatives[data]).") from e
        rows = []
        quote_by_ticker = {q.contract.ticker: q for q in self.quotes}
        for contract in self.contracts:
            quote = quote_by_ticker.get(contract.ticker)
            rows.append(
                {
                    "ticker": contract.ticker,
                    "underlying": contract.underlying,
                    "strike": contract.strike,
                    "expiration": contract.expiration,
                    "contract_type": contract.contract_type,
                    "close": quote.close if quote else None,
                    "volume": quote.volume if quote else None,
                    "vwap": quote.vwap if quote else None,
                }
            )
        return pd.DataFrame(rows)


@dataclass(frozen=True)
class RiskFreeRate:
    as_of: date
    rate: float  # decimal, e.g. 0.0425
    tenor_years: float
    source: str
