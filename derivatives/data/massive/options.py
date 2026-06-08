from __future__ import annotations

from collections.abc import Iterable
from datetime import date
from typing import Any

from derivatives.data.base import DataSource, parse_date
from derivatives.data.massive._client import MassiveRestClient
from derivatives.data.massive.stocks import MassiveStockHistorySource
from derivatives.data.types import OptionChain, OptionContract, OptionQuote, StockHistory


def parse_option_contract(row: dict[str, Any]) -> OptionContract:
    contract_type = str(row["contract_type"]).lower()
    if contract_type not in ("call", "put"):
        raise ValueError(f"Unsupported contract_type: {contract_type!r}")
    return OptionContract(
        ticker=str(row["ticker"]),
        underlying=str(row["underlying_ticker"]).upper(),
        strike=float(row["strike_price"]),
        expiration=parse_date(row["expiration_date"]),
        contract_type=contract_type,  # type: ignore[arg-type]
        shares_per_contract=float(row.get("shares_per_contract", 100.0)),
    )


def parse_option_contracts(payload: dict[str, Any]) -> list[OptionContract]:
    return [parse_option_contract(row) for row in (payload.get("results") or [])]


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


class MassiveOptionContractsSource(DataSource):
    """Option contract reference data from ``/v3/reference/options/contracts``."""

    def __init__(
        self,
        underlying: str,
        *,
        client: MassiveRestClient | None = None,
    ):
        self.underlying = underlying.upper()
        self.client = client or MassiveRestClient()

    @property
    def name(self) -> str:
        return f"massive:option_contracts:{self.underlying}"

    def fetch(self, as_of: date | None = None) -> tuple[OptionContract, ...]:
        target = as_of or date.today()
        contracts: list[OptionContract] = []
        path = "/v3/reference/options/contracts"
        params: dict[str, Any] | None = {
            "underlying_ticker": self.underlying,
            "as_of": target.isoformat(),
            "expiration_date.gte": target.isoformat(),
            "limit": 1000,
            "sort": "expiration_date",
            "order": "asc",
        }
        while path:
            payload = self.client.get(path, params=params)
            contracts.extend(parse_option_contracts(payload))
            next_url = payload.get("next_url")
            if not next_url:
                break
            path = next_url
            params = None
        if not contracts:
            raise RuntimeError(f"No option contracts returned for {self.underlying!r}.")
        return tuple(contracts)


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
        stock_history: StockHistory | None = None,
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

        contracts_src = MassiveOptionContractsSource(self.underlying, client=self.client)
        all_contracts = contracts_src.fetch(as_of=target)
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
