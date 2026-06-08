from __future__ import annotations

import pytest
from viz_fixtures import sample_priced_bundle

from derivatives.dashboards.dash import (
    create_iv_surface_app,
    create_jupyter_iv_surface_app,
    create_jupyter_risk_monitor_app,
    create_risk_monitor_app,
)


def test_create_risk_monitor_app():
    pytest.importorskip("dash")
    priced, chain, stock, _ = sample_priced_bundle()
    app = create_risk_monitor_app(priced, chain, stock)
    assert app is not None
    assert hasattr(app, "layout")


def test_create_iv_surface_app():
    pytest.importorskip("dash")
    priced, _, _, _ = sample_priced_bundle()
    app = create_iv_surface_app(priced)
    assert app is not None
    assert hasattr(app, "layout")


def test_create_jupyter_dash_apps():
    pytest.importorskip("dash")
    pytest.importorskip("jupyter_dash")
    priced, chain, stock, _ = sample_priced_bundle()
    assert create_jupyter_risk_monitor_app(priced, chain, stock) is not None
    assert create_jupyter_iv_surface_app(priced) is not None
