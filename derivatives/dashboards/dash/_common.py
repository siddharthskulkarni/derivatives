from __future__ import annotations

from typing import Any


def require_dash(use_jupyter: bool = False) -> tuple[Any, Any, Any, Any, Any]:
    try:
        if use_jupyter:
            from dash import Input, Output, dcc, html
            from jupyter_dash import JupyterDash

            return JupyterDash, dcc, html, Input, Output
        from dash import Dash, Input, Output, dcc, html

        return Dash, dcc, html, Input, Output
    except Exception as exc:
        extra = "jupyter-dash" if use_jupyter else "dash"
        raise ImportError(
            f"{extra} is required for derivatives dashboards. Install derivatives[viz]."
        ) from exc
