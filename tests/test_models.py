from __future__ import annotations

import json
import math
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pytest

from datasets.data.massive.stocks import parse_stock_aggs
from datasets.data.massive.treasury import parse_treasury_yields
from derivatives.data.types import (
    OptionChain,
    OptionContract,
    OptionQuote,
    StockBar,
    StockHistory,
)
from derivatives.models import (
    black_scholes_price,
    build_iv_surface,
    compute_greeks,
    fit_garch,
    forecast_volatility,
    implied_volatility,
    price_option_chain,
)
from derivatives.models.vol_surface import time_to_expiry_years
from derivatives.models.black_scholes import d1_d2

FIXTURES = Path(__file__).parent / "fixtures"
AS_OF = date(2026, 6, 6)


def _sample_history(n: int = 260, seed: int = 7) -> StockHistory:
    rng = np.random.default_rng(seed)
    prices = [100.0]
    for _ in range(n - 1):
        prices.append(prices[-1] * math.exp(rng.normal(0.0, 0.01)))
    bars = []
    for i, close in enumerate(prices):
        bars.append(
            StockBar(
                date=date(2025, 1, 1) + timedelta(days=i),
                open=close,
                high=close * 1.01,
                low=close * 0.99,
                close=close,
                volume=1_000_000.0,
            )
        )
    return StockHistory(symbol="SPY", as_of=bars[-1].date, bars=tuple(bars))


def test_black_scholes_call_hull_example():
    price = black_scholes_price("call", S=42, K=40, T=0.5, r=0.1, sigma=0.2)
    assert price == pytest.approx(4.76, abs=0.05)


def test_put_call_parity():
    S, K, T, r, sigma = 100.0, 100.0, 1.0, 0.05, 0.25
    call = black_scholes_price("call", S, K, T, r, sigma)
    put = black_scholes_price("put", S, K, T, r, sigma)
    assert call - put == pytest.approx(S - K * math.exp(-r * T), abs=1e-4)


def test_d1_d2_at_expiry():
    d1, d2 = d1_d2(105, 100, 0.0, 0.05, 0.2)
    assert d1 == math.inf
    assert d2 == math.inf


def test_greeks_finite_difference():
    S, K, T, r, sigma = 100.0, 100.0, 0.5, 0.03, 0.2
    analytical = compute_greeks("call", S, K, T, r, sigma)
    dS = 0.01
    price_up = black_scholes_price("call", S + dS, K, T, r, sigma)
    price_dn = black_scholes_price("call", S - dS, K, T, r, sigma)
    fd_delta = (price_up - price_dn) / (2 * dS)
    assert analytical.delta == pytest.approx(fd_delta, abs=0.01)


def test_implied_vol_round_trip():
    sigma = 0.22
    price = black_scholes_price("call", 100, 100, 0.75, 0.04, sigma)
    iv = implied_volatility("call", price, 100, 100, 0.75, 0.04)
    assert iv == pytest.approx(sigma, abs=1e-4)


def test_implied_vol_put_round_trip():
    sigma = 0.18
    price = black_scholes_price("put", 100, 105, 0.5, 0.03, sigma)
    iv = implied_volatility("put", price, 100, 105, 0.5, 0.03)
    assert iv == pytest.approx(sigma, abs=1e-4)


def test_implied_vol_returns_none_below_intrinsic():
    iv = implied_volatility("call", 1.0, 100, 90, 0.5, 0.04)
    assert iv is None


def test_implied_vol_returns_none_outside_bracket():
    iv = implied_volatility("call", 1000.0, 100, 100, 0.5, 0.04, vol_upper=1.0)
    assert iv is None


def test_garch_fit_and_forecast():
    history = _sample_history()
    fit = fit_garch(history)
    sigma = forecast_volatility(fit)
    assert sigma > 0
    assert 0 <= fit.persistence <= 1
    assert fit.omega >= 0


def test_pipeline_on_fixtures():
    stock = parse_stock_aggs(
        json.loads((FIXTURES / "massive_stock_aggs.json").read_text()),
        ticker="SPY",
        as_of=AS_OF,
    )
    treasury = parse_treasury_yields(
        json.loads((FIXTURES / "massive_treasury.json").read_text()),
        as_of=AS_OF,
    )
    contract = OptionContract(
        ticker="O:SPY260620C00530000",
        underlying="SPY",
        strike=530.0,
        expiration=date(2026, 6, 20),
        contract_type="call",
    )
    quote = OptionQuote(contract=contract, as_of=AS_OF, close=4.90)
    chain = OptionChain(
        underlying="SPY",
        as_of=AS_OF,
        spot=stock.spot(),
        contracts=(contract,),
        quotes=(quote,),
    )
    result = price_option_chain(chain, stock, treasury, use_garch=False)
    assert len(result.priced) == 1
    assert result.priced[0].model_price > 0
    assert result.priced[0].iv is not None
    assert len(result.surface.points) == 1


def test_time_to_expiry_same_day_uses_minimum_day():
    assert time_to_expiry_years(date(2026, 6, 8), date(2026, 6, 8)) == pytest.approx(1 / 365.0)
    assert time_to_expiry_years(date(2026, 6, 8), date(2026, 6, 7)) == 0.0


def test_build_iv_surface_skips_invalid_quotes():
    treasury = parse_treasury_yields(
        json.loads((FIXTURES / "massive_treasury.json").read_text()),
        as_of=AS_OF,
    )
    contract = OptionContract(
        ticker="O:SPY260620C00530000",
        underlying="SPY",
        strike=530.0,
        expiration=date(2026, 6, 20),
        contract_type="call",
    )
    chain = OptionChain(
        underlying="SPY",
        as_of=AS_OF,
        spot=531.0,
        contracts=(contract,),
        quotes=(),
    )
    surface = build_iv_surface(chain, treasury)
    assert surface.points == ()
