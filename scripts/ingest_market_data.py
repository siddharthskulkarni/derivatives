#!/usr/bin/env python3
"""Fetch and cache market data for equity derivatives workflows."""

from __future__ import annotations

import argparse
from datetime import date

from derivatives.data import (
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
    if use_cache:
        return CachedDataSource(source)
    return source


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest stock, treasury, and options data from Massive.com."
    )
    parser.add_argument("--as-of", type=_parse_date, default=date.today(), help="Valuation date")
    parser.add_argument("--underlying", type=str, default="SPY", help="Underlying ticker")
    parser.add_argument(
        "--garch-lookback",
        type=int,
        default=504,
        help="Trading days of stock history for GARCH (≈2 years on free tier)",
    )
    parser.add_argument("--expirations", type=int, default=4, help="Number of expiries in option grid")
    parser.add_argument(
        "--strikes-each-side",
        type=int,
        default=10,
        help="Strikes on each side of ATM per expiry",
    )
    parser.add_argument("--max-contracts", type=int, default=100, help="Cap option quote fetches")
    parser.add_argument("--no-cache", action="store_true", help="Skip disk cache")
    parser.add_argument("--skip-network", action="store_true", help="Skip network fetches")
    parser.add_argument("--skip-options", action="store_true", help="Skip option chain ingest")
    args = parser.parse_args()

    load_project_dotenv()
    as_of = args.as_of
    use_cache = not args.no_cache

    print(f"Valuation date: {as_of.isoformat()}")
    print(f"Underlying: {args.underlying.upper()}\n")

    if args.skip_network:
        print("Skipped network fetches (--skip-network).")
        return

    stock_src = _wrap_cache(
        MassiveStockHistorySource(args.underlying, lookback_days=args.garch_lookback),
        use_cache,
    )
    stock = stock_src.fetch(as_of=as_of)
    print(
        f"Stock {stock.symbol} ({stock.as_of}): {len(stock.bars)} bars, spot={stock.spot():.2f}"
    )

    treasury_src = _wrap_cache(MassiveTreasuryYieldsSource(), use_cache)
    treasury = treasury_src.fetch(as_of=as_of)
    latest = treasury.latest_point()
    y10 = latest.yield_10_year
    y10_txt = f"{y10:.2f}%" if y10 is not None else "n/a"
    print(f"Treasury yields ({treasury.as_of}): {len(treasury.points)} points, 10Y={y10_txt}")

    chain = None
    if not args.skip_options:
        est_calls = 2 + args.max_contracts
        est_minutes = est_calls / 5.0
        print(
            f"\nFetching option chain (up to {args.max_contracts} contracts, "
            f"~{est_calls} API calls, ~{est_minutes:.0f} min at 5 calls/min)..."
        )
        chain_src = _wrap_cache(
            MassiveOptionChainSource(
                args.underlying,
                stock_history=stock,
                num_expirations=args.expirations,
                strikes_each_side=args.strikes_each_side,
                max_contracts=args.max_contracts,
            ),
            use_cache,
        )
        chain = chain_src.fetch(as_of=as_of)
        print(
            f"Option chain {chain.underlying} ({chain.as_of}): "
            f"{len(chain.contracts)} contracts, {len(chain.quotes)} quotes, spot={chain.spot:.2f}"
        )

    out = write_processed_snapshots(as_of=as_of, stock=stock, treasury=treasury, chain=chain)
    print(f"\nWrote processed snapshots to {out}")
    print("Done.")


if __name__ == "__main__":
    main()
