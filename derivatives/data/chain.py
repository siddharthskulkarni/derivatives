from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any

from datasets.data import (
    DataSource,
    MassiveOptionContractsSource,
    MassiveRestClient,
    MassiveStockHistorySource,
    OhlcvHistory,
    OptionContract,
)

from derivatives.data.types import OptionChain, OptionQuote


def parse_option_prev_bar(
    payload: dict[str, Any],
    *,
    contract: OptionContract,
    as_of: date,
) -> OptionQuote:
    results = payload.get("results") or []
    if not results:
        raise RuntimeError(f"No previous-day bar for option {contract.ticker!r}.")
    row = results[0]
    return OptionQuote(
        contract=contract,
        as_of=as_of,
        close=float(row["c"]),
        volume=float(row["v"]) if row.get("v") is not None else None,
        vwap=float(row["vw"]) if row.get("vw") is not None else None,
    )


def filter_contracts_near_atm(
    contracts: Iterable[OptionContract],
    *,
    spot: float,
    as_of: date,
    num_expirations: int,
    strikes_each_side: int,
    max_contracts: int,
) -> list[OptionContract]:
    """Select a representative grid around ATM for IV surface work."""
    live = [c for c in contracts if c.expiration >= as_of]
    if not live:
        return []

    expirations = sorted({c.expiration for c in live})[: max(1, num_expirations)]
    selected: list[OptionContract] = []

    for expiration in expirations:
        exp_contracts = [c for c in live if c.expiration == expiration]
        strikes = sorted({c.strike for c in exp_contracts})
        if not strikes:
            continue
        atm_idx = min(range(len(strikes)), key=lambda i: abs(strikes[i] - spot))
        low = max(0, atm_idx - strikes_each_side)
        high = min(len(strikes), atm_idx + strikes_each_side + 1)
        allowed = set(strikes[low:high])
        for contract in exp_contracts:
            if contract.strike in allowed:
                selected.append(contract)
                if len(selected) >= max_contracts:
                    return selected

    return selected[:max_contracts]


class MassiveOptionPrevBarSource(DataSource):
    """Previous-day OHLC for one option contract."""

    def __init__(self, contract: OptionContract, *, client: MassiveRestClient | None = None):
        self.contract = contract
        self.client = client or MassiveRestClient()

    @property
    def name(self) -> str:
        safe = self.contract.ticker.replace(":", "_")
        return f"massive:option_prev:{safe}"

    def fetch(self, as_of: date | None = None) -> OptionQuote:
        target = as_of or date.today()
        payload = self.client.get(
            f"/v2/aggs/ticker/{self.contract.ticker}/prev",
            params={"adjusted": "true"},
        )
        return parse_option_prev_bar(payload, contract=self.contract, as_of=target)


class MassiveOptionChainSource(DataSource):
    """
    Build an EOD option chain: contracts near ATM + previous-day option bars.

    Free tier requires one API call per contract price (snapshot endpoint unavailable).
    """

    def __init__(
        self,
        underlying: str,
        *,
        stock_history: OhlcvHistory | None = None,
        num_expirations: int = 4,
        strikes_each_side: int = 10,
        max_contracts: int = 100,
        client: MassiveRestClient | None = None,
    ):
        self.underlying = underlying.upper()
        self.stock_history = stock_history
        self.num_expirations = int(num_expirations)
        self.strikes_each_side = int(strikes_each_side)
        self.max_contracts = int(max_contracts)
        self.client = client or MassiveRestClient()

    @property
    def name(self) -> str:
        return f"massive:option_chain:{self.underlying}"

    def fetch(self, as_of: date | None = None) -> OptionChain:
        target = as_of or date.today()

        history = self.stock_history
        if history is None:
            stock_src = MassiveStockHistorySource(
                self.underlying,
                lookback_days=5,
                client=self.client,
            )
            history = stock_src.fetch(as_of=target)
        spot = history.spot()

        contracts_src = MassiveOptionContractsSource(
            underlying_ticker=self.underlying,
            expiration_date_gte=target,
            client=self.client,
        )
        all_contracts = contracts_src.fetch(as_of=target).contracts
        selected = filter_contracts_near_atm(
            all_contracts,
            spot=spot,
            as_of=target,
            num_expirations=self.num_expirations,
            strikes_each_side=self.strikes_each_side,
            max_contracts=self.max_contracts,
        )
        if not selected:
            raise RuntimeError(f"No contracts selected for {self.underlying!r} near spot={spot}.")

        quotes: list[OptionQuote] = []
        for contract in selected:
            quote = MassiveOptionPrevBarSource(contract, client=self.client).fetch(as_of=target)
            quotes.append(quote)

        return OptionChain(
            underlying=self.underlying,
            as_of=target,
            spot=spot,
            contracts=tuple(selected),
            quotes=tuple(quotes),
        )
