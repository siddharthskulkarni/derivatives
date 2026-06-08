from __future__ import annotations

from datetime import date
from typing import Any

from derivatives.charts._common import empty_figure, require_plotly
from derivatives.models.vol_surface import VolSurface


def iv_surface_mesh_figure(
    surface: VolSurface,
    *,
    contract_type: str = "call",
) -> Any:
    """3D mesh of implied volatility over strike and expiration."""
    go = require_plotly()
    points = [p for p in surface.points if p.contract_type == contract_type and p.iv is not None]
    if not points:
        return empty_figure("IV surface")

    expirations = sorted({p.expiration for p in points})
    strikes = sorted({p.strike for p in points})
    exp_to_idx = {e: i for i, e in enumerate(expirations)}
    strike_to_idx = {s: i for i, s in enumerate(strikes)}

    z = [[None for _ in strikes] for _ in expirations]
    for p in points:
        z[exp_to_idx[p.expiration]][strike_to_idx[p.strike]] = p.iv

    fig = go.Figure(
        data=[
            go.Surface(
                x=strikes,
                y=[e.isoformat() for e in expirations],
                z=z,
                colorscale="Plasma",
                colorbar=dict(title="IV"),
            )
        ]
    )
    fig.update_layout(
        title=f"{surface.underlying} Implied Volatility Surface ({contract_type})",
        scene=dict(
            xaxis_title="Strike",
            yaxis_title="Expiration",
            zaxis_title="Implied vol",
            zaxis_tickformat=".1%",
        ),
        template="plotly_white",
    )
    return fig


def iv_smile_figure(
    surface: VolSurface,
    *,
    expiration: date | None = None,
    contract_type: str = "call",
) -> Any:
    """IV smile for a single expiration."""
    go = require_plotly()
    points = [p for p in surface.points if p.contract_type == contract_type and p.iv is not None]
    if not points:
        return empty_figure("IV smile")

    expirations = sorted({p.expiration for p in points})
    target = expiration or expirations[0]
    smile = [p for p in points if p.expiration == target]
    if not smile:
        return empty_figure("IV smile")

    smile.sort(key=lambda p: p.strike)
    fig = go.Figure(
        data=[
            go.Scatter(
                x=[p.strike for p in smile],
                y=[p.iv for p in smile],
                mode="lines+markers",
                name="Market IV",
                line=dict(color="#6a4c93"),
            )
        ]
    )
    fig.update_layout(
        title=f"{surface.underlying} IV smile ({target.isoformat()}, {contract_type})",
        xaxis_title="Strike",
        yaxis_title="Implied volatility",
        yaxis_tickformat=".1%",
        template="plotly_white",
    )
    return fig
