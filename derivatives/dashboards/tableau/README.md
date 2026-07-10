# Tableau exports

Generate Hyper extracts and CSV fallbacks from a priced option chain:

```python
from derivatives.dashboards.tableau.export import export_tableau_bundle

export_tableau_bundle(priced, chain, stock)
# → data/processed/{as_of}/tableau/
#     greeks_daily.hyper / .csv + risk_monitor.twbx (preferred)
#     iv_surface.hyper / .csv + iv_surface.twbx
#     vol_forecast.hyper / .csv + vol_forecast.twbx
```

## Open in Tableau Desktop

1. Run ingest + pricing pipeline to populate `data/processed/{as_of}/`.
2. Export the bundle (see above) or call individual `export_*_hyper()` functions.
3. **Open the packaged workbooks** (recommended — Hyper is embedded):
   - `data/processed/{as_of}/tableau/risk_monitor.twbx` → Greeks
   - `data/processed/{as_of}/tableau/iv_surface.twbx` → IV surface
   - `data/processed/{as_of}/tableau/vol_forecast.twbx` → GARCH forecasts
4. Fallback: open the standalone `.twb` files in the same folder, or connect
   directly to the `.csv` files via **Data → New Data Source → Text File**.

Each workbook is datasource-only (no pre-built sheets). Drag fields onto Rows/Columns
in Tableau to build views.

Install: `python3 -m pip install -e '.[tableau]'`
