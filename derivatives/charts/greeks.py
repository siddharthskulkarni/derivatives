from __future__ import annotations

from datetime import date
from typing import Any, Literal

from derivatives.charts._common import empty_figure, require_plotly
from derivatives.data.types import OptionChain
from derivatives.models.pipeline import PricedOptionChain

GreekName = Literal["delta", "gamma", "theta", "vega", "rho"]


def _contract_lookup(chain: OptionChain) -> dict[str, tuple[float, date, str]]:
    return {
        c.ticker: (c.strike, c.expiration, c.contract_type)
        for c in chain.contracts
    }


def _greek_value(priced: PricedOptionChain, name: GreekName, ticker: str) -> float | None:
    for row in priced.priced:
        if row.contract_ticker != ticker:
            continue
        greeks = row.greeks
        return getattr(greeks, name)
    return None


def greeks_by_strike_figure(
    priced: PricedOptionChain,
    chain: OptionChain,
    *,
    greek: GreekName = "delta",
    expiration: date | None = None,
    contract_type: str = "call",
) -> Any:
    """Line chart of a greek across strikes for one expiry."""
    go = require_plotly()
    meta = _contract_lookup(chain)
    expirations = sorted({m[1] for m in meta.values()})
    target_exp = expiration or (expirations[0] if expirations else None)
    if target_exp is None:
        return empty_figure(f"Greeks by strike ({greek})")

    strikes: list[float] = []
    values: list[float] = []
    for row in priced.priced:
        info = meta.get(row.contract_ticker)
        if info is None:
            continue
        strike, exp, ctype = info
        if exp != target_exp or ctype != contract_type:
            continue
        val = _greek_value(priced, greek, row.contract_ticker)
        if val is None:
            continue
        strikes.append(strike)
        values.append(val)

    if not strikes:
        return empty_figure(f"Greeks by strike ({greek})")

    order = sorted(range(len(strikes)), key=lambda i: strikes[i])
    strikes = [strikes[i] for i in order]
    values = [values[i] for i in order]

    fig = go.Figure(
        data=[
            go.Scatter(
                x=strikes,
                y=values,
                mode="lines+markers",
                name=greek,
                line=dict(color="#457b9d"),
            )
        ]
    )
    fig.update_layout(
        title=f"{greek.title()} by strike ({target_exp.isoformat()}, {contract_type})",
        xaxis_title="Strike",
        yaxis_title=greek.title(),
        template="plotly_white",
    )
    return fig


def greeks_heatmap_figure(
    priced: PricedOptionChain,
    chain: OptionChain,
    *,
    greek: GreekName = "delta",
    contract_type: str = "call",
) -> Any:
    """Heatmap of greek across strike (x) and expiration (y)."""
    go = require_plotly()
    meta = _contract_lookup(chain)
    expirations = sorted({m[1] for m in meta.values() if m[2] == contract_type})
    strikes = sorted({m[0] for m in meta.values() if m[2] == contract_type})
    if not expirations or not strikes:
        return empty_figure(f"Greeks heatmap ({greek})")

    z = []
    for exp in expirations:
        row_vals = []
        for strike in strikes:
            val = None
            for priced_row in priced.priced:
                info = meta.get(priced_row.contract_ticker)
                if info is None:
                    continue
                s, e, ctype = info
                if s == strike and e == exp and ctype == contract_type:
                    val = _greek_value(priced, greek, priced_row.contract_ticker)
                    break
            row_vals.append(val if val is not None else float("nan"))
        z.append(row_vals)

    fig = go.Figure(
        data=go.Heatmap(
            x=strikes,
            y=[e.isoformat() for e in expirations],
            z=z,
            colorscale="Viridis",
            colorbar=dict(title=greek.title()),
        )
    )
    fig.update_layout(
        title=f"{greek.title()} heatmap ({contract_type})",
        xaxis_title="Strike",
        yaxis_title="Expiration",
        template="plotly_white",
    )
    return fig
