from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from datasets.data.massive.options import parse_option_contracts
from datasets.data.massive.stocks import parse_stock_aggs
from datasets.data.massive.treasury import parse_treasury_yields

from derivatives.data.chain import parse_option_prev_bar
from derivatives.data.types import OptionChain, OhlcvBar, OhlcvHistory, StockBar, StockHistory
from derivatives.models.pipeline import PricedOptionChain, price_option_chain

FIXTURES = Path(__file__).parent / "fixtures"
AS_OF = date(2026, 6, 6)


def sample_stock_history(n: int = 260, seed: int = 7) -> StockHistory:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(prices[-1] * math.exp(rng.normal(0.0, 0.01)))
    bars = tuple(
        OhlcvBar(
            date=date(2025, 1, 1) + timedelta(days=i),
            open=px,
            high=px * 1.01,
            low=px * 0.99,
            close=px,
            volume=1_000_000.0,
        )
        for i, px in enumerate(prices)
    )
    return OhlcvHistory(symbol="SPY", as_of=bars[-1].date, bars=bars)


def sample_priced_bundle() -> tuple[PricedOptionChain, OptionChain, object, object]:
    stock = parse_stock_aggs(
        json.loads((FIXTURES / "massive_stock_aggs.json").read_text()),
        ticker="SPY",
        as_of=AS_OF,
    )
    treasury = parse_treasury_yields(
        json.loads((FIXTURES / "massive_treasury.json").read_text()),
        as_of=AS_OF,
    )
    contracts = parse_option_contracts(
        json.loads((FIXTURES / "massive_contracts.json").read_text())
    )
    prev = json.loads((FIXTURES / "massive_option_prev.json").read_text())
    quotes = [
        parse_option_prev_bar(prev, contract=contracts[0], as_of=AS_OF),
        parse_option_prev_bar(prev, contract=contracts[1], as_of=AS_OF),
    ]
    chain = OptionChain(
        underlying="SPY",
        as_of=AS_OF,
        spot=stock.spot(),
        contracts=tuple(contracts[:2]),
        quotes=tuple(quotes),
    )
    priced = price_option_chain(chain, stock, treasury, use_garch=False)
    return priced, chain, stock, treasury
