from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class LiquidityCriteria:
    min_mean_volume: float = 5.0
    min_last_volume: float = 0.0
    min_close: float = 0.0
    moneyness_min: float = 0.75
    moneyness_max: float = 1.25
    top_n_per_expiry: int = 5
    above_intrinsic: bool = True
    intrinsic_tolerance: float = 0.99


def _intrinsic_value(
    contract_type: str,
    spot: float,
    strike: float,
) -> float:
    if contract_type == "call":
        return max(spot - strike, 0.0)
    return max(strike - spot, 0.0)


def filter_liquid_contracts(
    frame: pd.DataFrame,
    spot: float,
    criteria: LiquidityCriteria | None = None,
) -> pd.DataFrame:
    """Filter option rows to liquid contracts suitable for IV work."""
    if frame.empty:
        return frame.copy()

    criteria = criteria or LiquidityCriteria()
    liquid = frame.copy()

    if "close" not in liquid.columns:
        raise ValueError("frame must include a 'close' column")
    if "mean_volume" not in liquid.columns:
        raise ValueError("frame must include a 'mean_volume' column")

    liquid = liquid.loc[liquid["close"] > criteria.min_close]
    liquid = liquid.loc[liquid["mean_volume"] >= criteria.min_mean_volume]

    if "last_volume" in liquid.columns:
        liquid = liquid.loc[liquid["last_volume"] > criteria.min_last_volume]

    if "strike" in liquid.columns:
        moneyness = liquid["strike"] / spot
        liquid = liquid.loc[
            (moneyness >= criteria.moneyness_min) & (moneyness <= criteria.moneyness_max)
        ]

    if criteria.above_intrinsic and "contract_type" in liquid.columns:
        intrinsic = liquid.apply(
            lambda row: _intrinsic_value(row["contract_type"], spot, row["strike"]),
            axis=1,
        )
        liquid = liquid.loc[liquid["close"] >= intrinsic * criteria.intrinsic_tolerance]

    if criteria.top_n_per_expiry > 0 and {"expiration", "contract_type"}.issubset(liquid.columns):
        ranked = liquid.sort_values("mean_volume", ascending=False)
        liquid = (
            ranked.groupby(["expiration", "contract_type"], group_keys=False)
            .head(criteria.top_n_per_expiry)
            .reset_index(drop=True)
        )

    return liquid.reset_index(drop=True)
