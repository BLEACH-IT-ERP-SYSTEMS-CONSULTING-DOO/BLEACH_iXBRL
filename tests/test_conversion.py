"""Assert both the number and the meaning of the output facts."""

import subprocess
import sys
from decimal import Decimal
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import openpyxl
import pytest

from bleach_ixbrl import Packager, Validator, convert
from bleach_ixbrl.auto_mapper import BUILTIN_CONCEPTS
from bleach_ixbrl.excel_reader import supported_formats
from bleach_ixbrl.numbers import amount
from bleach_ixbrl.selftest import self_test
from bleach_ixbrl.validator import NS
from bleach_ixbrl.workbook import create_template

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
LEI = "529900T8BM49AURSDO55"


def facts_in(path):
    root = ET.parse(path)
    values = {}
    for fact in root.findall(".//ix:nonFraction", NS):
        text = fact.text
        if fact.get("format") == "ixt:num-comma-decimal":
            text = text.replace(".", "").replace(",", ".")
        elif fact.get("format") == "ixt:num-dot-decimal":
            text = text.replace(",", "")
        value = Decimal(fact.get("sign", "") + text) * Decimal(10) ** int(fact.get("scale", "0"))
        key = fact.get("name").split(":")[1], fact.get("contextRef")
        assert key not in values
        assert fact.get("unitRef") == "U-EUR"
        values[key] = value
    return values


@pytest.mark.parametrize("extension", supported_formats())
def test_same_amounts_in_all_formats(tmp_path, extension):
    source = EXAMPLES / ("accounts" + extension)
    result = convert(
        str(source),
        str(tmp_path / "report.xhtml"),
        entity_identifier=LEI,
        fiscal_year="2026",
        package=True,
        validate_mode="structural",
    )
    assert result["success"], result
    assert (result["facts_count"], result["contexts_count"], result["units_count"]) == (8, 4, 1)
    assert facts_in(result["xhtml"]) == {
        ("Revenue", "FY-CY"): Decimal("1250"),
        ("Revenue", "FY-PY"): Decimal("1100"),
        ("CostOfSales", "FY-CY"): Decimal("-800.25"),
        ("CostOfSales", "FY-PY"): Decimal("-700"),
        ("ProfitLoss", "FY-CY"): Decimal("449.75"),
        ("ProfitLoss", "FY-PY"): Decimal("400"),
        ("CashAndCashEquivalents", "BS-CY"): Decimal("500.5"),
        ("CashAndCashEquivalents", "BS-PY"): Decimal("0"),
    }
    xml = ET.parse(result["xhtml"])
    assert {i.text for i in xml.findall(".//xbrli:instant", NS)} == {"2025-12-31", "2026-12-31"}
    assert {i.text for i in xml.findall(".//xbrli:identifier", NS)} == {LEI}
    assert {i.text for i in xml.findall(".//xbrli:measure", NS)} == {"iso4217:EUR"}
    with ZipFile(result["zip"]) as archive:
        assert archive.testzip() is None
        assert archive.read(f"{LEI}/reports/report.xhtml") == Path(result["xhtml"]).read_bytes()


def test_supplied_workbook_sign_and_scale(tmp_path):
    result = convert(
        str(EXAMPLES / "bilans_2025.xlsx"),
        str(tmp_path / "out.xhtml"),
        package=True,
        validate_mode="structural",
    )
    assert result["success"]
    facts = facts_in(result["xhtml"])
    assert len(facts) == 19
    assert facts["CostOfSales", "FY2025"] == -3_000_000_000
    assert facts["Revenue", "FY2025"] == 5_000_000_000
    assert facts["Equity", "BS-2025"] == 10_000_000_000
    assert (
        facts["Assets", "BS-2025"] == facts["Liabilities", "BS-2025"] + facts["Equity", "BS-2025"]
    )
    assert "LEI_PLACEHOLDER" not in Path(result["xhtml"]).read_text(encoding="utf-8")


def test_all_mappings(tmp_path):
    path = str(tmp_path / "concepts.xhtml")
    result = convert(str(EXAMPLES / "concepts.xlsx"), path, validate_mode="structural")
    assert result["success"], result
    facts = facts_in(path)
    assert {f"ifrs-full:{name}" for name, ctx in facts} == set(BUILTIN_CONCEPTS.values())
    assert len(facts) == 2 * len(set(BUILTIN_CONCEPTS.values()))
    book = openpyxl.load_workbook(EXAMPLES / "concepts.xlsx")
    labels = {row[1] for sheet in book for row in list(sheet.values)[1:]}
    assert labels == set(BUILTIN_CONCEPTS)


@pytest.mark.integration
@pytest.mark.parametrize(
    "source", sorted(EXAMPLES.glob("*")) + [None], ids=lambda p: p.name if p else "template"
)
def test_real_arelle_examples(tmp_path, source):
    if source is None:
        source = tmp_path / "template.xlsx"
        create_template(source)
    result = convert(
        str(source), str(tmp_path / "output.xhtml"), entity_identifier=LEI, package=True
    )
    assert result["success"], result["errors"]
    check = result["validation"]
    assert check["method"] == "arelle" and check["valid"]
    assert check["errors"] == check["warnings"] == []
    if source.name == "template.xlsx":
        assert facts_in(result["xhtml"])["Revenue", "FY2025"] == 5_000_000


def test_bundled_engine_positive_and_negative_control():
    assert self_test()


@pytest.mark.parametrize(
    "value,expected",
    [
        ("1.234,567", "1234.567"),
        ("1,234.567", "1234.567"),
        ("(2 001,05)", "-2001.05"),
        ("0", "0"),
        ("-0.009", "-0.009"),
    ],
)
def test_amounts(value, expected):
    assert amount(value) == Decimal(expected)


@pytest.mark.parametrize("value", ["NaN", "Inf", "1e999999", "1,2.3", "n/a"])
def test_invalid_amounts(value):
    with pytest.raises(ValueError):
        amount(value)


@pytest.mark.parametrize(
    "sheet,cell,value",
    [
        ("mapping", "H2", "+"),
        ("mapping", "E2", "U-MISSING"),
        ("mapping", "D2", "missing"),
        ("mapping", "B2", "B0"),
        ("mapping", "C2", "other:Foo"),
        ("mapping", "F2", "x"),
        ("bilans", "B3", None),
        ("contexts", "E2", "2026-01-01"),
    ],
)
def test_bad_source_cannot_be_packaged(tmp_path, sheet, cell, value):
    path = tmp_path / "report.xlsx"
    create_template(path)
    wb = openpyxl.load_workbook(path)
    wb[sheet][cell] = value
    wb.save(path)
    result = convert(
        str(path), str(path.with_suffix(".xhtml")), validate_mode="structural", package=True
    )
    assert result["errors"] and not result["success"] and not result["zip"]


def test_no_silent_fallback(tmp_path, monkeypatch):
    def unavailable():
        raise ImportError("arelle")

    monkeypatch.setattr("bleach_ixbrl.validator.engine_version", unavailable)
    result = convert(str(EXAMPLES / "accounts.csv"), str(tmp_path / "o.xhtml"), package=True)
    assert not result["success"] and not result["zip"]
    assert result["validation"]["method"] == "arelle"
    assert Validator().validate_structural(result["xhtml"]).valid


def test_prevent_overwrite_and_archive_traversal(tmp_path):
    path = tmp_path / "report.xlsx"
    create_template(path)
    original = path.read_bytes()
    assert not convert(str(path), str(path))["success"]
    assert original == path.read_bytes()
    with pytest.raises(ValueError):
        Packager().package(str(path), str(tmp_path / "pkg.zip"), "../bad")


def test_cli_template_creates_missing_output_directory(tmp_path):
    destination = tmp_path / "new folder" / "template.xlsx"
    subprocess.run(
        [sys.executable, str(EXAMPLES.parent / "cli.py"), "mapping-template", str(destination)],
        cwd=tmp_path,
        check=True,
    )
    assert openpyxl.load_workbook(destination).sheetnames == [
        "mapping",
        "contexts",
        "units",
        "bilans",
    ]
