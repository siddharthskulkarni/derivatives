from __future__ import annotations

import json
import time
from datetime import date
from pathlib import Path

_DEBUG_LOG = Path("/Users/siddharthkulkarni/Desktop/GITHUB/QFIN/.cursor/debug-3242e0.log")


def _debug_log(location: str, message: str, data: dict, hypothesis_id: str) -> None:
    # region agent log
    try:
        payload = {
            "sessionId": "3242e0",
            "timestamp": int(time.time() * 1000),
            "location": location,
            "message": message,
            "data": data,
            "hypothesisId": hypothesis_id,
            "runId": "post-fix",
        }
        with _DEBUG_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")
    except OSError:
        pass
    # endregion


from derivatives.dashboards.tableau.twb_builder import (
    build_csv_workbook_xml,
    build_hyper_workbook_xml,
    infer_fields_from_dataframe,
    write_csv_workbook,
    write_hyper_workbook,
    write_twbx_package,
)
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


def _hyper_safe_frame(frame):
    """Coerce nullable pandas dtypes that pantab/Hyper cannot ingest."""
    import numpy as np

    pd = _require_pandas()
    safe = frame.copy()
    for col in safe.columns:
        dtype_name = str(safe[col].dtype)
        if dtype_name in {"Float64", "Int64", "boolean"}:
            safe[col] = safe[col].astype("float64")
    return safe.where(safe.notna(), np.nan)


def _tableau_dir(as_of: date, output_dir: Path | None = None) -> Path:
    if output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir
    out = processed_snapshot_dir(as_of) / "tableau"
    out.mkdir(parents=True, exist_ok=True)
    return out


_GREEKS_COLUMNS = (
    "as_of",
    "underlying",
    "contract_ticker",
    "strike",
    "expiration",
    "contract_type",
    "market_price",
    "model_price",
    "sigma",
    "delta",
    "gamma",
    "theta",
    "vega",
    "rho",
)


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
    if not rows:
        return pd.DataFrame(columns=_GREEKS_COLUMNS)
    return pd.DataFrame(rows)


_IV_SURFACE_COLUMNS = (
    "as_of",
    "underlying",
    "strike",
    "expiration",
    "contract_type",
    "iv_market",
    "moneyness",
)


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
    if not rows:
        return pd.DataFrame(columns=_IV_SURFACE_COLUMNS)
    return pd.DataFrame(rows)


def vol_forecast_dataframe(
    stock: StockHistory,
    priced: PricedOptionChain,
    *,
    fit: GarchFitResult | None = None,
):
    pd = _require_pandas()
    garch_fit = fit or fit_garch(stock)
    sigma_1d = forecast_volatility(garch_fit, horizon=1)
    garch_sigma = priced.garch_sigma if priced.garch_sigma is not None else sigma_1d
    return pd.DataFrame(
        [
            {
                "as_of": stock.as_of,
                "underlying": stock.ticker,
                "garch_sigma": float(garch_sigma),
                "forecast_sigma_1d": float(sigma_1d),
                "forecast_sigma_5d": float(forecast_volatility(garch_fit, horizon=5)),
                "forecast_sigma_21d": float(forecast_volatility(garch_fit, horizon=21)),
            }
        ]
    )


def _finalize_tableau_workbook(
    frame,
    *,
    out: Path,
    twb_path: Path,
    twbx_path: Path,
    hyper_path: Path,
    csv_path: Path,
    caption: str,
    hyper_filename: str,
    csv_filename: str,
) -> None:
    frame.to_csv(csv_path, index=False)
    fields = infer_fields_from_dataframe(frame)
    hyper_ok = _write_hyper(frame, hyper_path)
    packaged_hyper = f"Data/{hyper_filename}"
    packaged_csv = f"Data/{csv_filename}"

    if hyper_ok and fields:
        twbx_xml = build_hyper_workbook_xml(
            caption=caption,
            hyper_dbname=packaged_hyper,
            fields=fields,
        )
        write_twbx_package(
            twbx_path,
            twb_xml=twbx_xml,
            data_files=[(hyper_path, packaged_hyper)],
        )
        write_hyper_workbook(
            twb_path,
            caption=caption,
            hyper_dbname=str(hyper_path.resolve()),
            fields=fields,
        )
        _debug_log(
            "export.py:_finalize_tableau_workbook",
            "wrote hyper twbx and standalone twb",
            {
                "caption": caption,
                "rows": len(frame),
                "twbx_path": str(twbx_path),
                "twb_path": str(twb_path),
                "packaged_hyper": packaged_hyper,
                "absolute_hyper": str(hyper_path.resolve()),
            },
            "H4",
        )
        return

    if hyper_path.exists():
        hyper_path.unlink()

    twbx_xml = build_csv_workbook_xml(
        caption=caption,
        csv_filename=packaged_csv,
        fields=fields,
    )
    write_twbx_package(
        twbx_path,
        twb_xml=twbx_xml,
        data_files=[(csv_path, packaged_csv)],
    )
    write_csv_workbook(
        twb_path,
        caption=caption,
        csv_filename=csv_filename,
        fields=fields,
    )
    _debug_log(
        "export.py:_finalize_tableau_workbook",
        "wrote csv twbx fallback",
        {
            "caption": caption,
            "rows": len(frame),
            "twbx_path": str(twbx_path),
            "packaged_csv": packaged_csv,
        },
        "H3",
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
    _finalize_tableau_workbook(
        frame,
        out=out,
        twb_path=out / "risk_monitor.twb",
        twbx_path=out / "risk_monitor.twbx",
        hyper_path=path,
        csv_path=out / "greeks_daily.csv",
        caption="greeks_daily",
        hyper_filename="greeks_daily.hyper",
        csv_filename="greeks_daily.csv",
    )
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
    _finalize_tableau_workbook(
        frame,
        out=out,
        twb_path=out / "iv_surface.twb",
        twbx_path=out / "iv_surface.twbx",
        hyper_path=path,
        csv_path=out / "iv_surface.csv",
        caption="iv_surface",
        hyper_filename="iv_surface.hyper",
        csv_filename="iv_surface.csv",
    )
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
    _finalize_tableau_workbook(
        frame,
        out=out,
        twb_path=out / "vol_forecast.twb",
        twbx_path=out / "vol_forecast.twbx",
        hyper_path=path,
        csv_path=out / "vol_forecast.csv",
        caption="vol_forecast",
        hyper_filename="vol_forecast.hyper",
        csv_filename="vol_forecast.csv",
    )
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
    if frame.empty or len(frame.columns) == 0:
        return False

    try:
        import pantab as pt
    except ImportError as e:  # pragma: no cover
        raise ImportError("pantab is required (install derivatives[tableau]).") from e
    try:
        safe_frame = _hyper_safe_frame(frame)
        pt.frame_to_hyper(safe_frame, str(path), table="Extract")
        return True
    except (RuntimeError, ValueError):
        return False
