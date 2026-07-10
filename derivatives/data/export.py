from __future__ import annotations

from datetime import date
from pathlib import Path

from datasets.data.paths import processed_snapshot_dir
from datasets.data.types import OhlcvHistory, TreasuryYieldCurve

from derivatives.data.types import OptionChain


def _require_pandas():
    try:
        import pandas as pd
    except ImportError as e:  # pragma: no cover
        raise ImportError("pandas is required (install derivatives[data]).") from e
    return pd


def write_processed_snapshots(
    *,
    as_of: date,
    stock: OhlcvHistory | None = None,
    treasury: TreasuryYieldCurve | None = None,
    chain: OptionChain | None = None,
    output_dir: Path | None = None,
) -> Path:
    """Write Parquet snapshots under ``data/processed/{as_of}/``."""
    pd = _require_pandas()
    out = output_dir or processed_snapshot_dir(as_of)
    out.mkdir(parents=True, exist_ok=True)

    if stock is not None:
        stock.to_pandas().reset_index().to_parquet(out / "stock_history.parquet", index=False)
    if treasury is not None:
        rows = []
        for point in treasury.points:
            row = {"date": point.date, **point.as_decimal_dict()}
            rows.append(row)
        pd.DataFrame(rows).to_parquet(out / "treasury.parquet", index=False)
    if chain is not None:
        chain.to_pandas().to_parquet(out / "option_chain.parquet", index=False)

    return out
