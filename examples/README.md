# Derivatives examples

## Option contracts DataFrame

Notebook: [`option_contracts.ipynb`](option_contracts.ipynb)

Builds reference tables for **SPX**, **Mini-SPX (`XSP`)**, and **RUT** (Russell 2000 index) with a **5-year live expiration window**, then builds an **XSP implied-volatility dataset** over a **2-year** window.

### Prerequisites

```bash
cd derivatives
python3 -m pip install -e '.[data]'

# Set MASSIVE_API_KEY in datasets/.env or derivatives/.env
```

Optional: cache inputs to parquet (offline-friendly):

```bash
cd ../datasets
python3 scripts/download_option_contracts.py --underlying SPX
python3 scripts/download_option_contracts.py --underlying XSP
python3 scripts/download_option_contracts.py --underlying RUT
python3 scripts/download_treasury_yields.py
```

The contract-reference section applies a 5-year expiration filter. The IV section fetches **XSP** bars over a **2-year** window, filters for liquidity, inverts BSM using Treasury-interpolated rates, and exports `data/processed/massive/iv_dataset/XSP_{date}.parquet`.

### Run

```bash
cd derivatives
jupyter notebook examples/option_contracts.ipynb
```
