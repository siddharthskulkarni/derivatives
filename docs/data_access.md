# Data access

Install optional dependencies:

```bash
python3 -m pip install -e '.[data]'
```

## Environment (Massive.com)

1. Create a free API key at [massive.com](https://massive.com).
2. Copy [`.env.example`](../.env.example) to `.env` and set `MASSIVE_API_KEY`.
3. The library loads `derivatives/.env` automatically (via `python-dotenv` when installed) without overriding existing shell variables.

```bash
export MASSIVE_API_KEY='your_key_here'  # optional if .env is set
```

## Free-tier rate limits

| Constraint | Value |
|------------|-------|
| REST calls | 5 per minute |
| Stock data | End-of-day (EOD) |
| Options data | EOD (Options Basic) |
| History | ~2 years (stocks/options) |
| Option chain snapshot | Not included on free tier |

Automated ingest scripts (Phase II) use a custom rate limiter and disk cache. See `scripts/ingest_market_data.py`.

## Data directories

| Path | Purpose |
|------|---------|
| `data/raw/` | Manual CSV fallbacks (gitignored) |
| `data/processed/` | Daily Parquet snapshots for models and Tableau (gitignored) |
| `~/.cache/derivatives/` | API response cache (override with `DERIVATIVES_DATA_DIR`) |
