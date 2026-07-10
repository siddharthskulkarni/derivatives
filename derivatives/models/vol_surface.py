from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from derivatives.data.rates import interpolate_treasury_rate
from derivatives.data.types import ContractType, OptionChain, TreasuryYieldCurve
from derivatives.models.implied_vol import implied_volatility


@dataclass(frozen=True)
class IVSurfacePoint:
    strike: float
    expiration: date
    contract_type: ContractType
    iv: float | None
    moneyness: float


@dataclass(frozen=True)
class VolSurface:
    underlying: str
    as_of: date
    spot: float
    points: tuple[IVSurfacePoint, ...]

    def to_pandas(self):
        try:
            import pandas as pd
        except ImportError as e:  # pragma: no cover
            raise ImportError("pandas is required (install derivatives[data]).") from e
        return pd.DataFrame(
            {
                "strike": [p.strike for p in self.points],
                "expiration": [p.expiration for p in self.points],
                "contract_type": [p.contract_type for p in self.points],
                "iv": [p.iv for p in self.points],
                "moneyness": [p.moneyness for p in self.points],
            }
        )


def time_to_expiry_years(as_of: date, expiration: date) -> float:
    days = (expiration - as_of).days
    if days < 0:
        return 0.0
    # Same-day (0DTE) expiries use ~1 calendar day for EOD marks.
    return max(days, 1) / 365.0


def build_iv_surface(
    chain: OptionChain,
    treasury: TreasuryYieldCurve,
    *,
    q: float = 0.0,
) -> VolSurface:
    """Build implied-vol grid by inverting Black-Scholes against market closes."""
    quote_by_ticker = {q.contract.ticker: q for q in chain.quotes}
    points: list[IVSurfacePoint] = []

    for contract in chain.contracts:
        quote = quote_by_ticker.get(contract.ticker)
        if quote is None or quote.close <= 0:
            continue
        tenor = time_to_expiry_years(chain.as_of, contract.expiration)
        if tenor <= 0:
            continue
        r = interpolate_treasury_rate(treasury, tenor)
        iv = implied_volatility(
            contract.contract_type,
            quote.close,
            chain.spot,
            contract.strike,
            tenor,
            r,
            q=q,
        )
        points.append(
            IVSurfacePoint(
                strike=contract.strike,
                expiration=contract.expiration,
                contract_type=contract.contract_type,
                iv=iv,
                moneyness=contract.strike / chain.spot,
            )
        )

    return VolSurface(
        underlying=chain.underlying,
        as_of=chain.as_of,
        spot=chain.spot,
        points=tuple(points),
    )
