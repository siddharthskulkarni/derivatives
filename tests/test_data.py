from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from unittest.mock import MagicMock, patch

import pandas as pd
import pytest
from datasets.data import DataSource
from datasets.data.massive.options import parse_option_contracts
from datasets.data.massive.stocks import parse_stock_aggs
from datasets.data.massive.treasury import parse_treasury_yields

from derivatives.data import (
    CachedDataSource,
    LiquidityCriteria,
    MassiveOptionChainSource,
    MassiveOptionPrevBarSource,
    MassiveRestClient,
    MassiveStockHistorySource,
    MassiveTreasuryYieldsSource,
    OptionChain,
    RateLimiter,
    StockHistory,
    TreasuryYieldCurve,
    build_iv_dataset,
    filter_contracts_near_atm,
    filter_liquid_contracts,
    interpolate_treasury_rate,
    risk_free_rate_for_tenor,
    write_processed_snapshots,
)
from derivatives.data.chain import parse_option_prev_bar

FIXTURES = Path(__file__).parent / "fixtures"
AS_OF = date(2026, 6, 6)


class _StaticSource(DataSource):
    def __init__(self, name: str, payload):
        self._name = name
        self.payload = payload
        self.calls = 0

    @property
    def name(self) -> str:
        return self._name

    def fetch(self, as_of: date | None = None):
        self.calls += 1
        return self.payload


def test_parse_stock_aggs_fixture():
    payload = json.loads((FIXTURES / "massive_stock_aggs.json").read_text())
    history = parse_stock_aggs(payload, ticker="SPY", as_of=AS_OF)
    assert history.symbol == "SPY"
    assert len(history.bars) == 2
    assert history.spot() == pytest.approx(531.25)


def test_parse_treasury_yields_fixture():
    payload = json.loads((FIXTURES / "massive_treasury.json").read_text())
    curve = parse_treasury_yields(payload, as_of=AS_OF)
    assert curve.as_of == AS_OF
    assert len(curve.points) == 2
    assert curve.latest_point().yield_10_year == pytest.approx(4.44)


def test_parse_option_contracts_fixture():
    payload = json.loads((FIXTURES / "massive_contracts.json").read_text())
    contracts = parse_option_contracts(payload)
    assert len(contracts) == 4
    assert contracts[0].underlying == "SPY"
    assert contracts[0].contract_type == "call"


def test_filter_contracts_near_atm():
    payload = json.loads((FIXTURES / "massive_contracts.json").read_text())
    contracts = parse_option_contracts(payload)
    selected = filter_contracts_near_atm(
        contracts,
        spot=531.0,
        as_of=AS_OF,
        num_expirations=2,
        strikes_each_side=0,
        max_contracts=10,
    )
    tickers = {c.ticker for c in selected}
    assert "O:SPY260620C00530000" in tickers
    assert "O:SPY260620P00530000" in tickers
    assert "O:SPY260718C00530000" in tickers


def test_interpolate_treasury_rate():
    payload = json.loads((FIXTURES / "massive_treasury.json").read_text())
    curve = parse_treasury_yields(payload, as_of=AS_OF)
    rate = interpolate_treasury_rate(curve, 2.5)
    assert 0.039 < rate < 0.041
    rfr = risk_free_rate_for_tenor(curve, as_of=AS_OF, tenor_years=2.5)
    assert rfr.rate == pytest.approx(rate)


def test_rate_limiter_waits():
    limiter = RateLimiter(calls_per_minute=60.0)
    with patch("datasets.data.massive._client.time.sleep") as mock_sleep:
        limiter.wait()
        limiter.wait()
        mock_sleep.assert_called_once()


@patch("datasets.data.massive._client.require_requests")
def test_massive_client_get(mock_req):
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"status": "OK", "results": []}
    mock_resp.raise_for_status = MagicMock()
    mock_req.return_value.get.return_value = mock_resp

    client = MassiveRestClient(api_key="test-key", calls_per_minute=600.0)
    out = client.get("/fed/v1/treasury-yields", params={"limit": 1})
    assert out["status"] == "OK"
    mock_req.return_value.get.assert_called_once()
    assert mock_req.return_value.get.call_args.kwargs["params"]["apiKey"] == "test-key"


@patch("datasets.data.massive.stocks.MassiveRestClient")
def test_massive_stock_history_source(mock_client_cls):
    payload = json.loads((FIXTURES / "massive_stock_aggs.json").read_text())
    mock_client_cls.return_value.get.return_value = payload

    src = MassiveStockHistorySource("SPY", lookback_days=30, client=mock_client_cls.return_value)
    history = src.fetch(as_of=AS_OF)
    assert isinstance(history, StockHistory)
    assert history.spot() == pytest.approx(531.25)


@patch("datasets.data.massive.treasury.MassiveRestClient")
def test_massive_treasury_source(mock_client_cls):
    payload = json.loads((FIXTURES / "massive_treasury.json").read_text())
    mock_client_cls.return_value.get.return_value = payload

    curve = MassiveTreasuryYieldsSource(client=mock_client_cls.return_value).fetch(as_of=AS_OF)
    assert isinstance(curve, TreasuryYieldCurve)


@patch("derivatives.data.chain.MassiveRestClient")
def test_massive_option_prev_bar(mock_client_cls):
    payload = json.loads((FIXTURES / "massive_option_prev.json").read_text())
    contracts = parse_option_contracts(
        json.loads((FIXTURES / "massive_contracts.json").read_text())
    )
    mock_client_cls.return_value.get.return_value = payload

    prev_src = MassiveOptionPrevBarSource(contracts[0], client=mock_client_cls.return_value)
    quote = prev_src.fetch(as_of=AS_OF)
    assert quote.close == pytest.approx(4.90)


@patch("derivatives.data.chain.MassiveRestClient")
def test_massive_option_chain_source(mock_client_cls):
    stock_payload = json.loads((FIXTURES / "massive_stock_aggs.json").read_text())
    contracts_payload = json.loads((FIXTURES / "massive_contracts.json").read_text())
    prev_payload = json.loads((FIXTURES / "massive_option_prev.json").read_text())

    client = mock_client_cls.return_value

    def _get(path_or_url, params=None):
        if "/v2/aggs/ticker/SPY/range" in path_or_url:
            return stock_payload
        if "/v3/reference/options/contracts" in path_or_url:
            return contracts_payload
        if "/prev" in path_or_url:
            return prev_payload
        raise AssertionError(f"unexpected path: {path_or_url}")

    client.get.side_effect = _get

    chain = MassiveOptionChainSource(
        "SPY",
        num_expirations=2,
        strikes_each_side=0,
        max_contracts=3,
        client=client,
    ).fetch(as_of=AS_OF)
    assert isinstance(chain, OptionChain)
    assert chain.spot == pytest.approx(531.25)
    assert len(chain.quotes) == 3


def test_cached_data_source_round_trip(tmp_path):
    payload = json.loads((FIXTURES / "massive_stock_aggs.json").read_text())
    history = parse_stock_aggs(payload, ticker="SPY", as_of=AS_OF)
    src = _StaticSource("test:stock", history)
    cached = CachedDataSource(src, cache_dir=tmp_path, max_age_hours=24.0)

    first = cached.fetch(as_of=AS_OF)
    second = cached.fetch(as_of=AS_OF)
    assert first.spot() == second.spot()
    assert src.calls == 1


def test_write_processed_snapshots(tmp_path):
    stock_payload = json.loads((FIXTURES / "massive_stock_aggs.json").read_text())
    treasury_payload = json.loads((FIXTURES / "massive_treasury.json").read_text())
    contracts_payload = json.loads((FIXTURES / "massive_contracts.json").read_text())
    prev_payload = json.loads((FIXTURES / "massive_option_prev.json").read_text())

    stock = parse_stock_aggs(stock_payload, ticker="SPY", as_of=AS_OF)
    treasury = parse_treasury_yields(treasury_payload, as_of=AS_OF)
    contracts = parse_option_contracts(contracts_payload)
    quote = parse_option_prev_bar(prev_payload, contract=contracts[0], as_of=AS_OF)
    chain = OptionChain(
        underlying="SPY",
        as_of=AS_OF,
        spot=stock.spot(),
        contracts=(contracts[0],),
        quotes=(quote,),
    )

    out = write_processed_snapshots(
        as_of=AS_OF,
        stock=stock,
        treasury=treasury,
        chain=chain,
        output_dir=tmp_path,
    )
    assert (out / "stock_history.parquet").is_file()
    assert (out / "treasury.parquet").is_file()
    assert (out / "option_chain.parquet").is_file()


def test_filter_liquid_contracts():
    frame = pd.DataFrame(
        [
            {
                "ticker": "O:XSP",
                "underlying": "XSP",
                "strike": 100.0,
                "expiration": date(2026, 12, 18),
                "contract_type": "call",
                "close": 5.0,
                "mean_volume": 20.0,
                "last_volume": 10.0,
            },
            {
                "ticker": "O:XSP2",
                "underlying": "XSP",
                "strike": 200.0,
                "expiration": date(2026, 12, 18),
                "contract_type": "call",
                "close": 0.01,
                "mean_volume": 1.0,
                "last_volume": 1.0,
            },
        ]
    )
    liquid = filter_liquid_contracts(frame, spot=100.0, criteria=LiquidityCriteria(min_mean_volume=5.0))
    assert len(liquid) == 1
    assert liquid.iloc[0]["ticker"] == "O:XSP"


def test_build_iv_dataset_uses_treasury_rate():
    payload = json.loads((FIXTURES / "massive_treasury.json").read_text())
    treasury = parse_treasury_yields(payload, as_of=AS_OF)
    frame = pd.DataFrame(
        [
            {
                "ticker": "O:XSP260620C00530000",
                "underlying": "XSP",
                "strike": 530.0,
                "expiration": date(2026, 6, 20),
                "contract_type": "call",
                "close": 12.0,
                "mean_volume": 50.0,
                "last_volume": 25.0,
            },
        ]
    )
    dataset = build_iv_dataset(frame, treasury, AS_OF, spot=531.0)
    assert len(dataset) == 1
    assert dataset.iloc[0]["risk_free_rate"] == pytest.approx(
        interpolate_treasury_rate(treasury, dataset.iloc[0]["tenor_years"])
    )
    assert dataset.iloc[0]["iv"] is not None
