from __future__ import annotations

from datetime import date
from typing import Any

from derivatives.charts.iv_surface import iv_smile_figure, iv_surface_mesh_figure
from derivatives.dashboards.dash._common import require_dash
from derivatives.models.pipeline import PricedOptionChain


def _expiration_options(priced: PricedOptionChain) -> list[date]:
    return sorted({p.expiration for p in priced.surface.points})


def create_iv_surface_app(
    priced: PricedOptionChain,
    *,
    use_jupyter: bool = False,
) -> Any:
    """Dash app for 3D IV surface and smile explorer."""
    DashClass, dcc, html, Input, Output = require_dash(use_jupyter=use_jupyter)
    expirations = _expiration_options(priced)
    default_exp = expirations[0].isoformat() if expirations else ""
    exp_options = [{"label": e.isoformat(), "value": e.isoformat()} for e in expirations]

    app = DashClass(__name__)
    app.title = "IV Surface Explorer"

    app.layout = html.Div(
        [
            html.H1(f"{priced.underlying} IV Surface"),
            html.Div(
                [
                    html.Label("Expiration"),
                    dcc.Dropdown(
                        id="iv-expiration-select",
                        options=exp_options,
                        value=default_exp,
                        clearable=False,
                    ),
                    html.Label("Contract type"),
                    dcc.Dropdown(
                        id="iv-type-select",
                        options=[
                            {"label": "Call", "value": "call"},
                            {"label": "Put", "value": "put"},
                        ],
                        value="call",
                        clearable=False,
                    ),
                ],
                style={"width": "240px", "padding": "1rem"},
            ),
            dcc.Graph(id="iv-surface-mesh"),
            dcc.Graph(id="iv-smile"),
        ]
    )

    @app.callback(
        [Output("iv-surface-mesh", "figure"), Output("iv-smile", "figure")],
        [Input("iv-expiration-select", "value"), Input("iv-type-select", "value")],
    )
    def _update(expiration_value: str, contract_type: str):
        exp = date.fromisoformat(expiration_value) if expiration_value else None
        surface = priced.surface
        return (
            iv_surface_mesh_figure(surface, contract_type=contract_type),
            iv_smile_figure(surface, expiration=exp, contract_type=contract_type),
        )

    return app


def create_jupyter_iv_surface_app(priced: PricedOptionChain) -> Any:
    return create_iv_surface_app(priced, use_jupyter=True)
