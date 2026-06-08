from __future__ import annotations

from datetime import date
from pathlib import Path

from derivatives.data.paths import processed_snapshot_dir
from derivatives.data.types import OptionChain, StockHistory
from derivatives.models.garch import GarchFitResult, fit_garch, forecast_volatility
from derivatives.models.pipeline import PricedOptionChain


def _require_pandas():
    try:
        import pandas as pd
    except ImportError as e:  # pragma: no cover
        raise ImportError("pandas is required (install derivatives[data]).") from e
    return pd


def _tableau_dir(as_of: date, output_dir: Path | None = None) -> Path:
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir
    out = processed_snapshot_dir(as_of) / "tableau"
    out.mkdir(parents=True, exist_ok=True)
    return out


def greeks_dataframe(priced: PricedOptionChain, chain: OptionChain):
    pd = _require_pandas()
    meta = {c.ticker: c for c in chain.contracts}
    rows = []
    for row in priced.priced:
        contract = meta.get(row.contract_ticker)
        if contract is None:
            continue
        rows.append(
            {
                "as_of": chain.as_of,
                "underlying": chain.underlying,
                "contract_ticker": row.contract_ticker,
                "strike": contract.strike,
                "expiration": contract.expiration,
                "contract_type": contract.contract_type,
                "market_price": row.market_price,
                "model_price": row.model_price,
                "sigma": row.sigma,
                "delta": row.greeks.delta,
                "gamma": row.greeks.gamma,
                "theta": row.greeks.theta,
                "vega": row.greeks.vega,
                "rho": row.greeks.rho,
            }
        )
    return pd.DataFrame(rows)


def iv_surface_dataframe(priced: PricedOptionChain):
    pd = _require_pandas()
    rows = []
    for point in priced.surface.points:
        rows.append(
            {
                "as_of": priced.as_of,
                "underlying": priced.underlying,
                "strike": point.strike,
                "expiration": point.expiration,
                "contract_type": point.contract_type,
                "iv_market": point.iv,
                "moneyness": point.moneyness,
            }
        )
    return pd.DataFrame(rows)


def vol_forecast_dataframe(
    stock: StockHistory,
    priced: PricedOptionChain,
    *,
    fit: GarchFitResult | None = None,
):
    pd = _require_pandas()
    garch_fit = fit or fit_garch(stock)
    return pd.DataFrame(
        [
            {
                "as_of": stock.as_of,
                "underlying": stock.ticker,
                "garch_sigma": priced.garch_sigma,
                "forecast_sigma_1d": forecast_volatility(garch_fit, horizon=1),
                "forecast_sigma_5d": forecast_volatility(garch_fit, horizon=5),
                "forecast_sigma_21d": forecast_volatility(garch_fit, horizon=21),
            }
        ]
    )


def export_greeks_hyper(
    priced: PricedOptionChain,
    chain: OptionChain,
    *,
    as_of: date | None = None,
    output_dir: Path | None = None,
) -> Path:
    out = _tableau_dir(as_of or chain.as_of, output_dir)
    path = out / "greeks_daily.hyper"
    frame = greeks_dataframe(priced, chain)
    frame.to_csv(out / "greeks_daily.csv", index=False)
    _write_hyper(frame, path)
    return path


def export_iv_surface_hyper(
    priced: PricedOptionChain,
    *,
    as_of: date | None = None,
    output_dir: Path | None = None,
) -> Path:
    effective = as_of if as_of is not None else priced.as_of
    if not isinstance(effective, date):
        raise TypeError("as_of must be a date when priced.as_of is not set.")
    out = _tableau_dir(effective, output_dir)
    path = out / "iv_surface.hyper"
    frame = iv_surface_dataframe(priced)
    frame.to_csv(out / "iv_surface.csv", index=False)
    _write_hyper(frame, path)
    return path


def export_vol_forecast_hyper(
    stock: StockHistory,
    priced: PricedOptionChain,
    *,
    fit: GarchFitResult | None = None,
    as_of: date | None = None,
    output_dir: Path | None = None,
) -> Path:
    out = _tableau_dir(as_of or stock.as_of, output_dir)
    path = out / "vol_forecast.hyper"
    frame = vol_forecast_dataframe(stock, priced, fit=fit)
    frame.to_csv(out / "vol_forecast.csv", index=False)
    _write_hyper(frame, path)
    return path


def export_tableau_bundle(
    priced: PricedOptionChain,
    chain: OptionChain,
    stock: StockHistory,
    *,
    fit: GarchFitResult | None = None,
    output_dir: Path | None = None,
) -> Path:
    """Export all Tableau-ready Hyper extracts and CSV fallbacks."""
    as_of = chain.as_of
    out = _tableau_dir(as_of, output_dir)
    export_greeks_hyper(priced, chain, as_of=as_of, output_dir=out)
    export_iv_surface_hyper(priced, as_of=as_of, output_dir=out)
    export_vol_forecast_hyper(stock, priced, fit=fit, as_of=as_of, output_dir=out)
    return out


def _write_hyper(frame, path: Path) -> bool:
    """Write a Hyper extract; returns False if the local Hyper engine is unavailable."""
    try:
        import pantab as pt
    except ImportError as e:  # pragma: no cover
        raise ImportError("pantab is required (install derivatives[tableau]).") from e
    try:
        pt.frame_to_hyper(frame, str(path), table="Extract")
        return True
    except RuntimeError:
        return False
