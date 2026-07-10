from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

from datasets.data import (
    MassiveOptionBarsSource,
    MassiveRestClient,
    OhlcvHistory,
    TreasuryYieldCurve,
    YahooIndexHistorySource,
    processed_data_dir,
)
from datasets.data.types import OptionContract

from derivatives.data.liquidity import LiquidityCriteria, filter_liquid_contracts
from derivatives.data.rates import interpolate_treasury_rate
from derivatives.models.implied_vol import implied_volatility
from derivatives.models.vol_surface import time_to_expiry_years

UNDERLYING_INDEX_SYMBOL: dict[str, str] = {
    "SPX": "^GSPC",
    "XSP": "^GSPC",
    "RUT": "^RUT",
}


def iv_dataset_dir() -> Path:
    return processed_data_dir() / "massive" / "iv_dataset"


def index_symbol_for_underlying(underlying: str) -> str:
    key = underlying.upper()
    if key not in UNDERLYING_INDEX_SYMBOL:
        raise ValueError(f"No index symbol mapping for underlying {underlying!r}")
    return UNDERLYING_INDEX_SYMBOL[key]


def fetch_spot(underlying: str, as_of: date) -> float:
    symbol = index_symbol_for_underlying(underlying)
    history = YahooIndexHistorySource(symbol, lookback_days=30).fetch(as_of=as_of)
    return history.spot()


def fetch_contract_bars(
    contract: OptionContract | str,
    as_of: date,
    *,
    lookback_days: int = 30,
    client: MassiveRestClient | None = None,
) -> OhlcvHistory:
    return MassiveOptionBarsSource(
        contract,
        lookback_days=lookback_days,
        client=client,
    ).fetch(as_of=as_of)


def bar_metrics_from_history(history: OhlcvHistory) -> dict[str, float | int]:
    if not history.bars:
        return {
            "bar_count": 0,
            "mean_volume": 0.0,
            "last_close": 0.0,
            "last_volume": 0.0,
        }
    last = history.bars[-1]
    volumes = [bar.volume for bar in history.bars]
    return {
        "bar_count": len(history.bars),
        "mean_volume": float(sum(volumes) / len(volumes)),
        "last_close": float(last.close),
        "last_volume": float(last.volume),
    }


def enrich_with_bar_metrics(
    contracts_frame: pd.DataFrame,
    as_of: date,
    *,
    lookback_days: int = 30,
    client: MassiveRestClient | None = None,
) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    rest_client = client or MassiveRestClient()

    for row in contracts_frame.itertuples(index=False):
        expiration = (
            row.expiration
            if isinstance(row.expiration, date)
            else date.fromisoformat(str(row.expiration))
        )
        contract = OptionContract(
            ticker=str(row.ticker),
            underlying=str(row.underlying),
            strike=float(row.strike),
            expiration=expiration,
            contract_type=str(row.contract_type),  # type: ignore[arg-type]
            shares_per_contract=float(getattr(row, "shares_per_contract", 100.0)),
            exercise_style=getattr(row, "exercise_style", None),
            primary_exchange=getattr(row, "primary_exchange", None),
        )
        history = fetch_contract_bars(
            contract,
            as_of,
            lookback_days=lookback_days,
            client=rest_client,
        )
        metrics = bar_metrics_from_history(history)
        rows.append(
            {
                "ticker": contract.ticker,
                "underlying": contract.underlying,
                "strike": contract.strike,
                "expiration": contract.expiration,
                "contract_type": contract.contract_type,
                "bar_count": metrics["bar_count"],
                "mean_volume": metrics["mean_volume"],
                "close": metrics["last_close"],
                "last_volume": metrics["last_volume"],
            }
        )

    return pd.DataFrame(rows)


def build_iv_dataset(
    contracts_frame: pd.DataFrame,
    treasury: TreasuryYieldCurve,
    as_of: date,
    *,
    spot: float | None = None,
    criteria: LiquidityCriteria | None = None,
) -> pd.DataFrame:
    """Build an IV-ready dataset from bar-enriched contracts and treasury rates."""
    if contracts_frame.empty:
        return contracts_frame.copy()

    underlying = str(contracts_frame["underlying"].iloc[0])
    spot_value = spot if spot is not None else fetch_spot(underlying, as_of)
    liquid = filter_liquid_contracts(contracts_frame, spot_value, criteria)

    if liquid.empty:
        return liquid

    rows: list[dict[str, object]] = []
    for row in liquid.itertuples(index=False):
        expiration = (
            row.expiration
            if isinstance(row.expiration, date)
            else date.fromisoformat(str(row.expiration))
        )
        tenor = time_to_expiry_years(as_of, expiration)
        if tenor <= 0:
            continue
        risk_free_rate = interpolate_treasury_rate(treasury, tenor)
        iv = implied_volatility(
            str(row.contract_type),  # type: ignore[arg-type]
            float(row.close),
            spot_value,
            float(row.strike),
            tenor,
            risk_free_rate,
        )
        rows.append(
            {
                "ticker": row.ticker,
                "underlying": row.underlying,
                "strike": float(row.strike),
                "expiration": expiration,
                "contract_type": row.contract_type,
                "spot": spot_value,
                "close": float(row.close),
                "volume": float(row.last_volume),
                "mean_volume": float(row.mean_volume),
                "tenor_years": tenor,
                "risk_free_rate": risk_free_rate,
                "iv": iv,
            }
        )

    return pd.DataFrame(rows)


def write_iv_dataset(
    frame: pd.DataFrame,
    *,
    underlying: str,
    as_of: date,
    output_path: Path | None = None,
) -> Path:
    out = output_path or iv_dataset_dir() / f"{underlying.upper()}_{as_of.isoformat()}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(out, index=False)
    return out
