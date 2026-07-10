# Derivatives examples

## Option contracts DataFrame

Notebook: [`option_contracts.ipynb`](option_contracts.ipynb)

### Prerequisites

```bash
cd derivatives
python3 -m pip install -e '.[data]'

# Set MASSIVE_API_KEY in datasets/.env or derivatives/.env
```

Optional: cache contracts to parquet (offline-friendly):

```bash
cd ../datasets
python3 scripts/download_option_contracts.py --underlying SPY
```

### Run

```bash
cd derivatives
jupyter notebook examples/option_contracts.ipynb
```
