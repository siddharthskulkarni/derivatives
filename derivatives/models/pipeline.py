from __future__ import annotations

from dataclasses import dataclass

from derivatives.data.rates import interpolate_treasury_rate
from derivatives.data.types import OptionChain, StockHistory, TreasuryYieldCurve
from derivatives.models.black_scholes import black_scholes_price
from derivatives.models.garch import fit_garch, forecast_volatility
from derivatives.models.greeks import Greeks, compute_greeks
from derivatives.models.implied_vol import implied_volatility
from derivatives.models.vol_surface import VolSurface, build_iv_surface, time_to_expiry_years


@dataclass(frozen=True)
class PricedOption:
    contract_ticker: str
    market_price: float
    model_price: float
    sigma: float
    time_to_expiry: float
    risk_free_rate: float
    iv: float | None
    greeks: Greeks


@dataclass(frozen=True)
class PricedOptionChain:
    underlying: str
    as_of: object
    spot: float
    garch_sigma: float | None
    priced: tuple[PricedOption, ...]
    surface: VolSurface


def price_option_chain(
    chain: OptionChain,
    stock: StockHistory,
    treasury: TreasuryYieldCurve,
    *,
    use_garch: bool = True,
    q: float = 0.0,
) -> PricedOptionChain:
    """
    Price an option chain with GARCH forecast vol, Treasury-interpolated rates,
    analytical greeks, and an IV surface from market closes.
    """
    garch_sigma: float | None = None
    if use_garch:
        fit = fit_garch(stock)
        garch_sigma = forecast_volatility(fit, horizon=1)

    sigma = garch_sigma if garch_sigma is not None else 0.20
    quote_by_ticker = {quote.contract.ticker: quote for quote in chain.quotes}
    priced: list[PricedOption] = []

    for contract in chain.contracts:
        quote = quote_by_ticker.get(contract.ticker)
        if quote is None:
            continue
        tenor = time_to_expiry_years(chain.as_of, contract.expiration)
        if tenor <= 0:
            continue
        r = interpolate_treasury_rate(treasury, tenor)
        model_price = black_scholes_price(
            contract.contract_type,
            chain.spot,
            contract.strike,
            tenor,
            r,
            sigma,
            q=q,
        )
        iv = implied_volatility(
            contract.contract_type,
            quote.close,
            chain.spot,
            contract.strike,
            tenor,
            r,
            q=q,
        )
        greeks = compute_greeks(
            contract.contract_type,
            chain.spot,
            contract.strike,
            tenor,
            r,
            sigma,
            q=q,
        )
        priced.append(
            PricedOption(
                contract_ticker=contract.ticker,
                market_price=quote.close,
                model_price=model_price,
                sigma=sigma,
                time_to_expiry=tenor,
                risk_free_rate=r,
                iv=iv,
                greeks=greeks,
            )
        )

    surface = build_iv_surface(chain, treasury, q=q)
    return PricedOptionChain(
        underlying=chain.underlying,
        as_of=chain.as_of,
        spot=chain.spot,
        garch_sigma=garch_sigma,
        priced=tuple(priced),
        surface=surface,
    )
