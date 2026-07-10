#!/usr/bin/env python3
"""
End-to-end derivatives quickstart.

Fetches SPY data from Massive.com (cached), runs GARCH + Black-Scholes pricing,
builds an IV surface, exports Tableau files, and optionally launches Dash.

Examples:
  python3 scripts/quickstart.py
  python3 scripts/quickstart.py --max-contracts 10
  python3 scripts/quickstart.py --skip-options          # stock + treasury only (~2 API calls)
  python3 scripts/quickstart.py --serve                 # open risk monitor dashboard
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from derivatives import fit_garch, forecast_volatility, price_option_chain  # noqa: E402
from derivatives.dashboards import create_risk_monitor_app, export_tableau_bundle  # noqa: E402
from derivatives.data import (  # noqa: E402
    CachedDataSource,
    MassiveOptionChainSource,
    MassiveStockHistorySource,
    MassiveTreasuryYieldsSource,
    load_project_dotenv,
    write_processed_snapshots,
)


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _wrap_cache(source, use_cache: bool):
    return CachedDataSource(source) if use_cache else source


def main() -> None:
    parser = argparse.ArgumentParser(description="Derivatives library quickstart.")
    parser.add_argument("--as-of", type=_parse_date, default=date.today(), help="Valuation date")
    parser.add_argument("--underlying", type=str, default="SPY", help="Underlying ticker")
    parser.add_argument("--max-contracts", type=int, default=10, help="Option quotes to fetch")
    parser.add_argument("--expirations", type=int, default=3, help="Expiries in option grid")
    parser.add_argument("--strikes-each-side", type=int, default=5, help="Strikes each side of ATM")
    parser.add_argument("--garch-lookback", type=int, default=504, help="Stock history for GARCH")
    parser.add_argument("--no-cache", action="store_true", help="Skip API disk cache")
    parser.add_argument("--skip-options", action="store_true", help="Skip option chain (faster)")
    parser.add_argument("--no-export", action="store_true", help="Skip Tableau export")
    parser.add_argument(
        "--serve",
        action="store_true",
        help="Launch Plotly Dash risk monitor (requires options data)",
    )
    args = parser.parse_args()

    load_project_dotenv()
    use_cache = not args.no_cache
    as_of = args.as_of
    underlying = args.underlying.upper()

    print(f"Valuation date: {as_of.isoformat()}")
    print(f"Underlying: {underlying}\n")

    stock_src = _wrap_cache(
        MassiveStockHistorySource(underlying, lookback_days=args.garch_lookback),
        use_cache,
    )
    stock = stock_src.fetch(as_of=as_of)
    print(f"Stock: {len(stock.bars)} bars, spot={stock.spot():.2f}")

    treasury_src = _wrap_cache(MassiveTreasuryYieldsSource(), use_cache)
    treasury = treasury_src.fetch(as_of=as_of)
    y10 = treasury.latest_point().yield_10_year
    y10_txt = f"{y10:.2f}%" if y10 is not None else "n/a"
    print(f"Treasury: {len(treasury.points)} points, 10Y={y10_txt}")

    garch_fit = fit_garch(stock)
    garch_sigma = forecast_volatility(garch_fit, horizon=1)
    print(f"GARCH forecast σ (1d): {garch_sigma:.2%}\n")

    chain = None
    result = None
    if not args.skip_options:
        est_calls = 2 + args.max_contracts
        print(
            f"Fetching option chain (≤{args.max_contracts} contracts, "
            f"~{est_calls} API calls at 5/min)..."
        )
        chain_src = _wrap_cache(
            MassiveOptionChainSource(
                underlying,
                stock_history=stock,
                num_expirations=args.expirations,
                strikes_each_side=args.strikes_each_side,
                max_contracts=args.max_contracts,
            ),
            use_cache,
        )
        chain = chain_src.fetch(as_of=as_of)
        print(
            f"Chain: {len(chain.contracts)} contracts, "
            f"{len(chain.quotes)} quotes, spot={chain.spot:.2f}"
        )

        result = price_option_chain(chain, stock, treasury)
        iv_count = sum(1 for p in result.surface.points if p.iv is not None)
        print(f"Model σ: {result.garch_sigma:.2%}")
        print(f"IV surface points: {len(result.surface.points)} ({iv_count} with IV)")

        if result.priced:
            sample = result.priced[0]
            print(
                f"Sample {sample.contract_ticker}: "
                f"market={sample.market_price:.2f}, "
                f"model={sample.model_price:.2f}, "
                f"Δ={sample.greeks.delta:.3f}"
            )
    else:
        print("Skipped option chain (--skip-options).")

    out = write_processed_snapshots(as_of=as_of, stock=stock, treasury=treasury, chain=chain)
    print(f"\nParquet snapshots: {out}")

    if result is not None and chain is not None and not args.no_export:
        tableau_dir = export_tableau_bundle(result, chain, stock)
        print(f"Tableau exports: {tableau_dir}")
        print(f"  Open in Tableau Desktop: {tableau_dir / 'risk_monitor.twbx'}")

    if args.serve:
        if result is None or chain is None:
            raise SystemExit("--serve requires option chain data (omit --skip-options).")
        print("\nStarting Dash risk monitor at http://127.0.0.1:8050/ (Ctrl+C to stop)")
        app = create_risk_monitor_app(result, chain, stock, garch_fit=garch_fit)
        app.run(debug=False, host="127.0.0.1", port=8050)

    print("\nDone.")


if __name__ == "__main__":
    main()
