from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from datasets.data.types import (
    OhlcvBar,
    OhlcvHistory,
    OptionContract,
    TreasuryYieldCurve,
    TreasuryYieldPoint,
)

ContractType = Literal["call", "put"]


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


# deprecated aliases
StockBar = OhlcvBar
StockHistory = OhlcvHistory

__all__ = [
    "ContractType",
    "OhlcvBar",
    "OhlcvHistory",
    "OptionChain",
    "OptionContract",
    "OptionQuote",
    "RiskFreeRate",
    "StockBar",
    "StockHistory",
    "TreasuryYieldCurve",
    "TreasuryYieldPoint",
]
