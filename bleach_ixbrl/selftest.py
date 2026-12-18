"""Offline smoke test used by the Windows installer and CI."""

from pathlib import Path
from tempfile import TemporaryDirectory

from .arelle_engine import engine_version, run_arelle

SCHEMA = """<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema"
 xmlns:xbrli="http://www.xbrl.org/2003/instance" targetNamespace="urn:bleach:test"
 elementFormDefault="qualified">
 <xs:import namespace="http://www.xbrl.org/2003/instance"
  schemaLocation="http://www.xbrl.org/2003/xbrl-instance-2003-12-31.xsd"/>
 <xs:element name="Amount" type="xbrli:monetaryItemType" substitutionGroup="xbrli:item"
  xbrli:periodType="duration" nillable="true"/>
</xs:schema>"""


def self_test():
    from webapp.app import ROOT, app

    from .converter import convert

    with TemporaryDirectory() as tmp:
        directory = Path(tmp)
        report = directory / "example.xhtml"
        result = convert(
            str(ROOT.parent / "examples" / "bilans_2025.xlsx"),
            str(report),
            validate_mode="structural",
            package=True,
        )
        if not result["success"] or result["facts_count"] != 19:
            raise RuntimeError(result["errors"])
        with app.test_client() as client:
            for path in ("/", "/static/app.js", "/template", "/health"):
                if client.get(path).status_code != 200:
                    raise RuntimeError(path)

        # Validate an isolated local schema, independent of any downloaded taxonomy.
        from jinja2 import Environment, FileSystemLoader

        from .taxonomy_config import get_taxonomy

        (directory / "test.xsd").write_text(SCHEMA, encoding="utf-8")
        env = Environment(loader=FileSystemLoader(ROOT.parent / "templates"), autoescape=True)
        template = env.get_template("report_template.xhtml")
        document = template.render(
            namespaces={"test": "urn:bleach:test"},
            taxonomy=get_taxonomy("ifrs"),
            ixt_namespace=get_taxonomy("ifrs")["ixt_namespace"],
            schema_ref="test.xsd",
            contexts=[
                dict(
                    id="FY",
                    entity_scheme="urn:bleach",
                    entity_identifier="demo",
                    start_date="2025-01-01",
                    end_date="2025-12-31",
                )
            ],
            units=[dict(id="EUR", measure="iso4217:EUR")],
            facts=[
                dict(
                    name="test:Amount",
                    ctx="FY",
                    unit="EUR",
                    scale=0,
                    decimals=0,
                    display="42",
                    is_numeric=True,
                )
            ],
        )
        report.write_text(document, encoding="utf-8")
        errors, _ = run_arelle(report, "test.xsd", offline_test=True)
        if errors:
            raise RuntimeError(errors)
        invalid = document.replace("test:Amount", "test:Undefined")
        report.write_text(invalid, encoding="utf-8")
        errors, _ = run_arelle(report, "test.xsd", offline_test=True)
        if not any("missingReferences" in error for error in errors):
            raise RuntimeError(f"Unexpected Arelle result for negative control: {errors}")
    return engine_version()


def check_examples():
    """Exercise the installed conversion stack, including all spreadsheet readers."""
    from zipfile import ZipFile

    from webapp.app import EXAMPLES, SAMPLES

    from .converter import convert

    if len(SAMPLES) < 8:
        raise RuntimeError("Incomplete example collection")
    with TemporaryDirectory() as tmp:
        for name in SAMPLES:
            result = convert(str(EXAMPLES / name), str(Path(tmp) / "report.xhtml"), package=True)
            expected = {"bilans_2025.xlsx": 19, "concepts.xlsx": 104}.get(name, 8)
            if (
                not result["success"]
                or result["facts_count"] != expected
                or result["validation"]["method"] != "arelle"
            ):
                raise RuntimeError(f"{name}: {result['errors']}")
            with ZipFile(result["zip"]) as archive:
                if archive.testzip() is not None:
                    raise RuntimeError(f"Invalid ZIP for {name}")
