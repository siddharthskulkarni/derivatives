# Data access

Low-level Massive.com fetchers live in the sibling [`datasets`](../datasets/) package. The `derivatives` package re-exports those sources and adds domain-specific composition (`MassiveOptionChainSource`, rates interpolation, snapshot export).

Install optional dependencies:

```bash
cd derivatives
python3 -m pip install -e '.[data]'
```

This installs `datasets[data]` from `../datasets` plus pandas/pyarrow/requests.

## Environment (Massive.com)

1. Create a free API key at [massive.com](https://massive.com).
2. Set `MASSIVE_API_KEY` in [`datasets/.env`](../datasets/.env.example) or `derivatives/.env` (see below).
3. `load_project_dotenv()` loads the nearest `.env` walking up from the `datasets` package (typically `datasets/.env`).

```bash
export MASSIVE_API_KEY='your_key_here'  # optional if .env is set
```

See the [`datasets` README](../datasets/README.md) for full provider documentation (stocks, options contracts, option bars, treasury yields).

## Free-tier rate limits

| Constraint | Value |
|------------|-------|
| REST calls | **5 per minute** |
| Stock data | End-of-day (EOD) |
| Options data | EOD (Options Basic) |
| Stock/options history | ~2 years |
| Option chain snapshot | **Not included** on free tier |

Ingest scripts use a custom `RateLimiter` (~12s between calls) and **do not** use the Massive Python SDK (its auto-pagination can trigger 429 errors on free accounts).

### Approximate API call budget (daily SPY ingest)

| Step | Endpoint | Calls |
|------|----------|-------|
| Stock history | `/v2/aggs/ticker/{ticker}/range/1/day/...` | 1 |
| Treasury yields | `/fed/v1/treasury-yields` | 1 |
| Option contracts | `/v3/reference/options/contracts` | 1–N (pagination) |
| Option EOD prices | `/v2/aggs/ticker/{optionsTicker}/prev` | 1 per contract |

Default ingest (`--max-contracts 100`) uses roughly **102+ calls** (~20 minutes at 5/min). Use `--skip-options` for a quick stock + rates pull.

## Python usage

### Stock history

```python
from datetime import date
from derivatives.data import MassiveStockHistorySource, CachedDataSource

src = CachedDataSource(MassiveStockHistorySource("SPY", lookback_days=504))
history = src.fetch(as_of=date(2026, 6, 6))
print(history.spot())
```

### Treasury yields (risk-free rate)

```python
from derivatives.data import MassiveTreasuryYieldsSource, risk_free_rate_for_tenor

curve = MassiveTreasuryYieldsSource().fetch(as_of=date(2026, 6, 6))
rfr = risk_free_rate_for_tenor(curve, as_of=date(2026, 6, 6), tenor_years=0.25)
print(rfr.rate)  # decimal
```

### Option contracts (reference index)

```python
from datasets.data import Dataset, MassiveOptionContractsSource

source = MassiveOptionContractsSource(underlying_ticker="SPY", expired=False)
contracts_frame = Dataset(source, source.datasets()[0]).to_dataframe()
print(contracts_frame.head())
```

### Option chain (EOD, free tier)

```python
from derivatives.data import MassiveOptionChainSource

chain = MassiveOptionChainSource(
    "SPY",
    num_expirations=4,
    strikes_each_side=10,
    max_contracts=50,
).fetch(as_of=date(2026, 6, 6))
print(chain.to_pandas().head())
```

Paid plans can use Massive's **Option Chain Snapshot** (`/v3/snapshot/options/{underlying}`) for a single-call chain with greeks and IV; this library builds the chain from reference contracts + previous-day bars instead.

## CLI ingest

```bash
python3 scripts/ingest_market_data.py --as-of 2026-06-06 --underlying SPY
python3 scripts/ingest_market_data.py --skip-options          # stock + treasury only
python3 scripts/ingest_market_data.py --no-cache --max-contracts 20
```

Writes Parquet snapshots to `data/processed/{as_of}/`:

- `stock_history.parquet`
- `treasury.parquet`
- `option_chain.parquet`

## Data directories

| Path | Purpose |
|------|---------|
| `data/raw/` | Manual CSV fallbacks (gitignored) |
| `data/processed/` | Daily Parquet snapshots (gitignored) |
| `~/.cache/datasets/` | API JSON cache (override with `DATASETS_DATA_DIR`) |
