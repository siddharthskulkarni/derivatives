from __future__ import annotations

import pytest
from viz_fixtures import sample_priced_bundle, sample_stock_history

from derivatives.charts import (
    bs_price_vs_market_figure,
    garch_forecast_figure,
    greeks_by_strike_figure,
    greeks_heatmap_figure,
    iv_smile_figure,
    iv_surface_mesh_figure,
    realized_vs_garch_figure,
)
from derivatives.models.garch import fit_garch


def test_greeks_by_strike_figure():
    pytest.importorskip("plotly")
    priced, chain, stock, _ = sample_priced_bundle()
    fig = greeks_by_strike_figure(priced, chain, greek="delta")
    assert hasattr(fig, "data")
    assert fig.layout.title.text is not None


def test_greeks_heatmap_figure():
    pytest.importorskip("plotly")
    priced, chain, _, _ = sample_priced_bundle()
    fig = greeks_heatmap_figure(priced, chain, greek="gamma")
    assert hasattr(fig, "data")


def test_iv_surface_mesh_figure():
    pytest.importorskip("plotly")
    priced, _, _, _ = sample_priced_bundle()
    fig = iv_surface_mesh_figure(priced.surface)
    assert hasattr(fig, "data")


def test_iv_smile_figure():
    pytest.importorskip("plotly")
    priced, _, _, _ = sample_priced_bundle()
    fig = iv_smile_figure(priced.surface)
    assert hasattr(fig, "data")


def test_bs_price_vs_market_figure():
    pytest.importorskip("plotly")
    priced, chain, _, _ = sample_priced_bundle()
    fig = bs_price_vs_market_figure(priced, chain)
    assert len(fig.data) >= 1


def test_garch_figures():
    pytest.importorskip("plotly")
    stock = sample_stock_history()
    fit = fit_garch(stock)
    assert garch_forecast_figure(fit).layout.title.text is not None
    assert realized_vs_garch_figure(stock, fit).layout.title.text is not None
