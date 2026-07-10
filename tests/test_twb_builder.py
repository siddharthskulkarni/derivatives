from __future__ import annotations

import xml.etree.ElementTree as ET

import pytest

from derivatives.dashboards.tableau.twb_builder import (
    build_hyper_workbook_xml,
    infer_fields_from_dataframe,
    write_hyper_workbook,
)


def test_build_hyper_workbook_has_required_schema():
    pytest.importorskip("pandas")
    import pandas as pd

    frame = pd.DataFrame(
        {
            "delta": [0.5],
            "strike": [100.0],
            "expiration": [pd.Timestamp("2026-06-20")],
        }
    )
    xml = build_hyper_workbook_xml(
        caption="greeks_daily",
        hyper_dbname="Data/greeks_daily.hyper",
        fields=infer_fields_from_dataframe(frame),
    )
    root = ET.fromstring(xml)
    assert root.attrib["source-build"]
    assert root.attrib["source-platform"]
    columns = root.findall("./datasources/datasource/column")
    assert columns
    assert all(col.attrib["name"].startswith("[") and col.attrib["name"].endswith("]") for col in columns)
    assert root.find("./worksheets") is None
    assert root.find("./windows") is None
    assert "windows" not in xml
    federated = root.find("./datasources/datasource/connection[@class='federated']")
    assert federated is not None
    assert federated.find("metadata-records") is not None
    assert root.find("./datasources/datasource/metadata-records") is None


def test_write_hyper_workbook(tmp_path):
    pytest.importorskip("pandas")
    import pandas as pd

    frame = pd.DataFrame({"iv_market": [0.2], "strike": [100.0]})
    path = write_hyper_workbook(
        tmp_path / "iv_surface.twb",
        caption="iv_surface",
        hyper_dbname="Data/iv_surface.hyper",
        fields=infer_fields_from_dataframe(frame),
    )
    content = path.read_text(encoding="utf-8")
    assert "source-build='2022.4.0'" in content
    assert "ManifestByVersion" not in content
    assert "name='[iv_market]'" in content
    assert "<worksheets>" not in content
    assert "class='federated'" in content
    assert content.index("class='federated'") < content.index("<metadata-records>")


def test_write_twbx_package_contains_data_hyper(tmp_path):
    pytest.importorskip("pandas")
    import zipfile

    import pandas as pd

    from derivatives.dashboards.tableau.twb_builder import (
        build_hyper_workbook_xml,
        infer_fields_from_dataframe,
        write_twbx_package,
    )

    frame = pd.DataFrame({"delta": [0.5], "strike": [100.0]})
    hyper_path = tmp_path / "greeks_daily.hyper"
    hyper_path.write_bytes(b"hyper-stub")
    fields = infer_fields_from_dataframe(frame)
    xml = build_hyper_workbook_xml(
        caption="greeks_daily",
        hyper_dbname="Data/greeks_daily.hyper",
        fields=fields,
    )
    twbx_path = write_twbx_package(
        tmp_path / "risk_monitor.twbx",
        twb_xml=xml,
        data_files=[(hyper_path, "Data/greeks_daily.hyper")],
    )
    with zipfile.ZipFile(twbx_path) as archive:
        names = archive.namelist()
    assert "risk_monitor.twb" in names
    assert "Data/greeks_daily.hyper" in names
    assert "Data/greeks_daily.hyper" in xml
