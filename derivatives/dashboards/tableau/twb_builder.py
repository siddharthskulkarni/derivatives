"""Generate Tableau-compatible .twb and .twbx workbooks for Hyper extracts."""

from __future__ import annotations

import json
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape

_DEBUG_LOG = Path("/Users/siddharthkulkarni/Desktop/GITHUB/QFIN/.cursor/debug-3242e0.log")


def _debug_log(location: str, message: str, data: dict, hypothesis_id: str) -> None:
    # region agent log
    try:
        payload = {
            "sessionId": "3242e0",
            "timestamp": int(time.time() * 1000),
            "location": location,
            "message": message,
            "data": data,
            "hypothesisId": hypothesis_id,
            "runId": "post-fix",
        }
        with _DEBUG_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload) + "\n")
    except OSError:
        pass
    # endregion


@dataclass(frozen=True)
class TwbField:
    name: str
    kind: str  # string | real | date
    caption: str | None = None
    role: str | None = None
    field_type: str | None = None


_KNOWN_FIELD_KINDS = {
    "as_of": "date",
    "expiration": "date",
    "underlying": "string",
    "contract_ticker": "string",
    "contract_type": "string",
    "strike": "real",
    "market_price": "real",
    "model_price": "real",
    "sigma": "real",
    "delta": "real",
    "gamma": "real",
    "theta": "real",
    "vega": "real",
    "rho": "real",
    "iv_market": "real",
    "moneyness": "real",
    "garch_sigma": "real",
    "forecast_sigma_1d": "real",
    "forecast_sigma_5d": "real",
    "forecast_sigma_21d": "real",
}


_KIND_META = {
    "string": {
        "datatype": "string",
        "role": "dimension",
        "type": "nominal",
        "remote_type": "129",
        "local_type": "string",
        "aggregation": "Count",
    },
    "real": {
        "datatype": "real",
        "role": "measure",
        "type": "quantitative",
        "remote_type": "5",
        "local_type": "real",
        "aggregation": "Sum",
    },
    "date": {
        "datatype": "date",
        "role": "dimension",
        "type": "ordinal",
        "remote_type": "133",
        "local_type": "date",
        "aggregation": "Year",
    },
}


def _bracket(name: str) -> str:
    return f"[{name}]"


def _datasource_id(caption: str) -> str:
    token = caption.replace(" ", "_").replace(".", "_").lower()
    return f"hyper.{token}"


def _leaf_connection_id(caption: str) -> str:
    return f"{_datasource_id(caption)}leaf"


def _infer_kind(column: str, dtype: str) -> str:
    if column in _KNOWN_FIELD_KINDS:
        return _KNOWN_FIELD_KINDS[column]
    if dtype.startswith("datetime") or dtype == "datetime64[ns]":
        return "date"
    if dtype in {"float64", "float32", "Float64", "int64", "int32", "Int64"}:
        return "real"
    if dtype == "object" or dtype == "string":
        return "string"
    return "real"


def infer_fields_from_dataframe(frame) -> list[TwbField]:
    fields: list[TwbField] = []
    for column in frame.columns:
        kind = _infer_kind(str(column), str(frame[column].dtype))
        fields.append(TwbField(name=str(column), kind=kind))
    return fields


def _field_xml_parts(
    fields: list[TwbField],
    *,
    parent_name: str,
) -> tuple[list[str], list[str]]:
    datasource_columns: list[str] = ["      <aliases enabled='yes' />"]
    metadata_lines: list[str] = []
    parent = escape(parent_name)

    for ordinal, field in enumerate(fields):
        meta = _KIND_META[field.kind]
        role = field.role or meta["role"]
        field_type = field.field_type or meta["type"]
        caption_text = escape(field.caption or field.name.replace("_", " ").title())
        bracket_name = escape(_bracket(field.name))
        datasource_columns.append(
            "      <column "
            f"caption='{caption_text}' "
            f"datatype='{meta['datatype']}' "
            f"name='{bracket_name}' "
            f"role='{role}' "
            f"type='{field_type}' />"
        )
        metadata_lines.extend(
            [
                "        <metadata-record class='column'>",
                f"          <remote-name>{escape(field.name)}</remote-name>",
                f"          <remote-type>{meta['remote_type']}</remote-type>",
                f"          <local-name>{bracket_name}</local-name>",
                f"          <parent-name>{parent}</parent-name>",
                f"          <remote-alias>{escape(field.name)}</remote-alias>",
                f"          <ordinal>{ordinal}</ordinal>",
                f"          <local-type>{meta['local_type']}</local-type>",
                f"          <aggregation>{meta['aggregation']}</aggregation>",
                "          <contains-null>true</contains-null>",
                "        </metadata-record>",
            ]
        )
    return datasource_columns, metadata_lines


def _workbook_shell(caption: str, ds_id: str, connection_block: str, datasource_columns: list[str]) -> str:
    caption_attr = escape(caption)
    ds_id_attr = escape(ds_id)
    columns = "\n".join(datasource_columns)
    return (
        "<?xml version='1.0' encoding='utf-8' ?>\n"
        "<workbook "
        "source-build='2022.4.0' "
        "source-platform='mac' "
        "version='18.1' "
        "xmlns:user='http://www.tableausoftware.com/xml/user'>\n"
        "  <preferences />\n"
        "  <datasources>\n"
        f"    <datasource caption='{caption_attr}' inline='true' name='{ds_id_attr}' version='18.1'>\n"
        f"{connection_block}\n"
        f"{columns}\n"
        "    </datasource>\n"
        "  </datasources>\n"
        "</workbook>\n"
    )


def build_hyper_workbook_xml(
    *,
    caption: str,
    hyper_dbname: str,
    fields: list[TwbField],
) -> str:
    ds_id = _datasource_id(caption)
    leaf_id = _leaf_connection_id(caption)
    datasource_columns, metadata_lines = _field_xml_parts(fields, parent_name="[Extract]")
    hyper_name = escape(hyper_dbname)
    caption_attr = escape(caption)
    leaf_id_attr = escape(leaf_id)
    connection_block = (
        "      <connection class='federated'>\n"
        "        <named-connections>\n"
        f"          <named-connection caption='{caption_attr}' name='{leaf_id_attr}'>\n"
        "            <connection "
        "authentication='auth-none' "
        "author-locale='en_US' "
        "class='hyper' "
        f"dbname='{hyper_name}' "
        "default-settings='yes' "
        "port='' "
        "sslmode='' "
        "username='tableau_internal_user'>\n"
        "              <calculations>\n"
        "                <calculation column='[Number of Records]' formula='1' />\n"
        "              </calculations>\n"
        "            </connection>\n"
        "          </named-connection>\n"
        "        </named-connections>\n"
        f"        <relation connection='{leaf_id_attr}' name='Extract' table='[Extract].[Extract]' type='table' />\n"
        "        <calculations>\n"
        "          <calculation column='[Number of Records]' formula='1' />\n"
        "        </calculations>\n"
        "        <metadata-records>\n"
        f"{chr(10).join(metadata_lines)}\n"
        "        </metadata-records>\n"
        "      </connection>"
    )
    return _workbook_shell(caption, ds_id, connection_block, datasource_columns)


def build_csv_workbook_xml(
    *,
    caption: str,
    csv_filename: str,
    fields: list[TwbField],
) -> str:
    ds_id = f"textscan.{_datasource_id(caption).removeprefix('hyper.')}"
    leaf_id = f"{ds_id}leaf"
    table_name = escape(f"[{csv_filename}]")
    csv_name = escape(csv_filename)
    caption_attr = escape(caption)
    leaf_id_attr = escape(leaf_id)
    datasource_columns, metadata_lines = _field_xml_parts(fields, parent_name=f"[{csv_filename}]")
    connection_block = (
        "      <connection class='federated'>\n"
        "        <named-connections>\n"
        f"          <named-connection caption='{caption_attr}' name='{leaf_id_attr}'>\n"
        "            <connection "
        "class='textscan' "
        "charset='UTF-8' "
        "directory='' "
        f"filename='{csv_name}' "
        "header='yes' "
        "locale='en_US' "
        "separator=',' "
        "skip-blank-lines='no' />\n"
        "          </named-connection>\n"
        "        </named-connections>\n"
        f"        <relation connection='{leaf_id_attr}' name='{csv_name}' table='{table_name}' type='table' />\n"
        "        <metadata-records>\n"
        f"{chr(10).join(metadata_lines)}\n"
        "        </metadata-records>\n"
        "      </connection>"
    )
    return _workbook_shell(caption, ds_id, connection_block, datasource_columns)


def write_csv_workbook(
    path: Path,
    *,
    caption: str,
    csv_filename: str,
    fields: list[TwbField],
) -> Path:
    xml = build_csv_workbook_xml(caption=caption, csv_filename=csv_filename, fields=fields)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(xml, encoding="utf-8")
    return path


def write_hyper_workbook(
    path: Path,
    *,
    caption: str,
    hyper_dbname: str,
    fields: list[TwbField],
) -> Path:
    xml = build_hyper_workbook_xml(
        caption=caption,
        hyper_dbname=hyper_dbname,
        fields=fields,
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(xml, encoding="utf-8")
    return path


def write_twbx_package(
    twbx_path: Path,
    *,
    twb_xml: str,
    data_files: list[tuple[Path, str]],
) -> Path:
    """Write a packaged Tableau workbook (.twbx) with embedded data files."""
    twbx_path.parent.mkdir(parents=True, exist_ok=True)
    twb_name = f"{twbx_path.stem}.twb"
    with zipfile.ZipFile(twbx_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(twb_name, twb_xml)
        for source, target in data_files:
            archive.write(source, target)
    _debug_log(
        "twb_builder.py:write_twbx_package",
        "wrote twbx package",
        {
            "twbx_path": str(twbx_path),
            "twb_name": twb_name,
            "data_files": [target for _, target in data_files],
            "zip_size": twbx_path.stat().st_size,
        },
        "H4",
    )
    return twbx_path
