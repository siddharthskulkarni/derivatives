#!/usr/bin/env python3
"""Fetch and cache market data for equity derivatives workflows (Phase II)."""

from __future__ import annotations

import argparse
from datetime import date


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest stock, treasury, and options data from Massive.com."
    )
    parser.add_argument("--as-of", type=_parse_date, default=date.today(), help="Valuation date")
    parser.add_argument("--underlying", type=str, default="SPY", help="Underlying ticker")
    parser.add_argument("--no-cache", action="store_true", help="Skip disk cache")
    parser.add_argument("--skip-network", action="store_true", help="Skip network fetches")
    args = parser.parse_args()

    print(f"Valuation date: {args.as_of.isoformat()}")
    print(f"Underlying: {args.underlying}")
    print("Data ingest is not implemented yet (Phase II).")


if __name__ == "__main__":
    main()
