from __future__ import annotations

from typing import Any


def require_plotly() -> Any:
    try:
        import plotly.graph_objects as go
    except Exception as exc:
        raise ImportError(
            "Plotly is required for derivatives.charts. Install derivatives[viz] to use figures."
        ) from exc
    return go


def empty_figure(title: str) -> Any:
    go = require_plotly()
    fig = go.Figure()
    fig.update_layout(
        title=title,
        annotations=[
            {
                "text": "No data available",
                "showarrow": False,
                "x": 0.5,
                "y": 0.5,
                "xref": "paper",
                "yref": "paper",
                "font": {"size": 16},
            }
        ],
        template="plotly_white",
    )
    return fig
