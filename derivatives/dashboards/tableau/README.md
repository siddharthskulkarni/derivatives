# Tableau exports

Generate Hyper extracts and CSV fallbacks from a priced option chain:

```python
from derivatives.dashboards.tableau.export import export_tableau_bundle

export_tableau_bundle(priced, chain, stock)
# → data/processed/{as_of}/tableau/
#     greeks_daily.hyper / .csv
#     iv_surface.hyper / .csv
#     vol_forecast.hyper / .csv
```

## Open in Tableau Desktop

1. Run ingest + pricing pipeline to populate `data/processed/{as_of}/`.
2. Export the bundle (see above) or call individual `export_*_hyper()` functions.
3. **Risk monitor:** open [`templates/risk_monitor.twb`](templates/risk_monitor.twb) or connect to `greeks_daily.hyper`.
4. **IV surface:** open [`templates/iv_surface.twb`](templates/iv_surface.twb) or connect to `iv_surface.hyper`.

If a template prompts for a data source, point it at the `.hyper` or `.csv` file in the same `tableau/` folder.

Install: `python3 -m pip install -e '.[tableau]'`
