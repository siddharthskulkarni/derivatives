from __future__ import annotations

import derivatives
from derivatives.data import CachedDataSource, DataSource, load_project_dotenv


def test_package_version() -> None:
    assert derivatives.__version__ == "0.1.0"


def test_public_api_exports() -> None:
    assert DataSource.__name__ == "DataSource"
    assert CachedDataSource.__name__ == "CachedDataSource"
    assert callable(load_project_dotenv)


def test_subpackages_importable() -> None:
    import derivatives.charts
    import derivatives.dashboards
    import derivatives.dashboards.dash
    import derivatives.dashboards.tableau
    import derivatives.models

    assert derivatives.charts.__doc__ is not None
    assert derivatives.models.__doc__ is not None
