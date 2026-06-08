from __future__ import annotations

from datetime import date

from derivatives.data.types import RiskFreeRate, TreasuryYieldCurve


def interpolate_treasury_rate(curve: TreasuryYieldCurve, tenor_years: float) -> float:
    """
    Linear interpolation on constant-maturity Treasury yields (decimal).
    Uses the latest available point on or before ``curve.as_of``.
    """
    if tenor_years <= 0:
        raise ValueError("tenor_years must be positive.")

    point = curve.latest_point()
    grid = point.as_decimal_dict()
    if not grid:
        raise RuntimeError("No treasury yields available for interpolation.")

    tenors = sorted(grid)
    if tenor_years <= tenors[0]:
        return grid[tenors[0]]
    if tenor_years >= tenors[-1]:
        return grid[tenors[-1]]

    for left, right in zip(tenors, tenors[1:]):
        if left <= tenor_years <= right:
            weight = (tenor_years - left) / (right - left)
            return grid[left] + weight * (grid[right] - grid[left])

    return grid[tenors[-1]]


def risk_free_rate_for_tenor(
    curve: TreasuryYieldCurve,
    *,
    as_of: date,
    tenor_years: float,
    source: str = "massive:treasury_yields",
) -> RiskFreeRate:
    return RiskFreeRate(
        as_of=as_of,
        rate=interpolate_treasury_rate(curve, tenor_years),
        tenor_years=tenor_years,
        source=source,
    )
