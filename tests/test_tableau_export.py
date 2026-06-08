from __future__ import annotations

import pytest
from viz_fixtures import AS_OF, sample_priced_bundle

from derivatives.dashboards.tableau.export import (
    export_greeks_hyper,
    export_iv_surface_hyper,
    export_tableau_bundle,
    export_vol_forecast_hyper,
    greeks_dataframe,
    iv_surface_dataframe,
)


def test_greeks_dataframe_columns():
    pytest.importorskip("pandas")
    priced, chain, _, _ = sample_priced_bundle()
    frame = greeks_dataframe(priced, chain)
    assert {"delta", "gamma", "strike", "expiration"}.issubset(frame.columns)
    assert len(frame) >= 1


def test_iv_surface_dataframe_columns():
    pytest.importorskip("pandas")
    priced, _, _, _ = sample_priced_bundle()
    frame = iv_surface_dataframe(priced)
    assert {"iv_market", "strike", "moneyness"}.issubset(frame.columns)


def test_export_tableau_bundle(tmp_path, monkeypatch):
    pytest.importorskip("pandas")

    def _stub_hyper(frame, path):
        path.write_bytes(b"hyper-stub")
        return True

    monkeypatch.setattr(
        "derivatives.dashboards.tableau.export._write_hyper",
        _stub_hyper,
    )
    priced, chain, stock, _ = sample_priced_bundle()
    out = export_tableau_bundle(priced, chain, stock, output_dir=tmp_path)
    assert (out / "greeks_daily.hyper").is_file()
    assert (out / "greeks_daily.csv").is_file()
    assert (out / "iv_surface.hyper").is_file()
    assert (out / "vol_forecast.hyper").is_file()


def test_export_individual_hyper_files(tmp_path, monkeypatch):
    pytest.importorskip("pandas")

    def _stub_hyper(frame, path):
        path.write_bytes(b"hyper-stub")
        return True

    monkeypatch.setattr(
        "derivatives.dashboards.tableau.export._write_hyper",
        _stub_hyper,
    )
    priced, chain, stock, _ = sample_priced_bundle()
    assert export_greeks_hyper(priced, chain, as_of=AS_OF, output_dir=tmp_path).is_file()
    assert export_iv_surface_hyper(priced, as_of=AS_OF, output_dir=tmp_path).is_file()
    assert export_vol_forecast_hyper(stock, priced, as_of=AS_OF, output_dir=tmp_path).is_file()
