"""
Converter — glavni orchestrator za Excel → iXBRL konverziju.

Proces:
  1. Čita mapping tabelu iz Excel-a (Mapper)
  2. Gradi kontekste i jedinice (ContextBuilder)
  3. Generiše XHTML pomoću Jinja2 šablona
  4. (Opciono) Validira (Validator)
  5. (Opciono) Pakuje u ZIP (Packager)
"""

from __future__ import annotations

import os
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from .about import AUTHOR, COMPANY, NAME, VERSION
from .auto_mapper import AutoMapper, AutoMapResult
from .context_builder import ContextBuilder
from .mapper import Mapper, MappingResult
from .packager import Packager
from .taxonomy_config import get_taxonomy
from .validator import ValidationResult, Validator


class Converter:
    """Glavni konverter — Excel → iXBRL pipeline."""

    def __init__(
        self,
        excel_path: str,
        taxonomy: str = "esef",
        mapping_sheet: str = "mapping",
        contexts_sheet: str = "contexts",
        units_sheet: str = "units",
        template_dir: str | None = None,
        entity_identifier: str = "LEI_PLACEHOLDER",
        entity_scheme: str | None = None,
        fiscal_year: str = "2025",
    ):
        self.excel_path = excel_path
        self.taxonomy_key = taxonomy
        self.taxonomy = get_taxonomy(taxonomy)
        self.mapping_sheet = mapping_sheet
        self.contexts_sheet = contexts_sheet
        self.units_sheet = units_sheet
        self.entity_identifier = entity_identifier
        self.entity_scheme = entity_scheme
        self.fiscal_year = fiscal_year

        # Template dir — default je templates/ u paketu
        if template_dir is None:
            template_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
        self.template_dir = os.path.abspath(template_dir)

        # Rezultati
        self.mapping_result: MappingResult | None = None
        self.context_builder: ContextBuilder | None = None
        self.validation_result: ValidationResult | None = None
        self.output_xhtml: str | None = None
        self.output_zip: str | None = None
        self.auto_result: AutoMapResult | None = None
        self.company_info: dict = {}
        self.notes: list[dict] = []

    def convert(
        self,
        output_path: str = "report.xhtml",
        validate: bool = True,
        package: bool = False,
        zip_path: str | None = None,
        validate_mode: str = "arelle",
    ) -> dict:
        """
        Glavna metoda — izvršava ceo pipeline.

        Args:
            output_path: putanja za izlazni XHTML fajl
            validate: da li validira nakon generisanja
            package: da li pakuje u ZIP
            zip_path: putanja za ZIP (default: output_path sa .zip)
            validate_mode: "structural" ili "arelle"

        Returns:
            dict sa statusom, putanjama i rezultatima
        """
        result = {
            "success": False,
            "excel": self.excel_path,
            "taxonomy": self.taxonomy_key,
            "xhtml": None,
            "zip": None,
            "validation": None,
            "facts_count": 0,
            "contexts_count": 0,
            "units_count": 0,
            "errors": [],
            "warnings": [],
            "info": [],
        }

        self.company_info, self.notes, self.auto_result = {}, [], None
        destination = Path(output_path).resolve()
        archive = Path(zip_path or destination.with_suffix(".zip")).resolve()
        source = Path(self.excel_path).resolve()
        if source == destination or (package and archive in (source, destination)):
            result["errors"].append("Ulaz, XHTML i ZIP moraju biti različiti fajlovi.")
            return result

        try:
            self._read_source()
            result["warnings"].extend(self.mapping_result.warnings)
            result["errors"].extend(self.mapping_result.errors)
            if not self.mapping_result.entries and not result["errors"]:
                result["errors"].append(
                    "Nema mapiranih stavki. Proverite nazive i vrednosti kolona."
                )
            if result["errors"]:
                return result
            self._check_concepts()
            result["facts_count"] = len(self.mapping_result.entries)
            result["contexts_count"] = len(self.context_builder.contexts)
            result["units_count"] = len(self.context_builder.units)
            if self.entity_identifier == "LEI_PLACEHOLDER":
                result["warnings"].append(
                    "Probni identifikator. Unesite LEI pre upotrebe izveštaja."
                )
            xhtml = self._render_xhtml()
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_text(xhtml, encoding="utf-8")
            result["xhtml"] = self.output_xhtml = str(destination)
        except Exception as exc:
            result["errors"].append(f"Konverzija — {exc}")
            return result

        if validate:
            self.validation_result = Validator(self.taxonomy_key).validate(
                str(destination), validate_mode
            )
            result["validation"] = asdict(self.validation_result)
            if not self.validation_result.valid:
                result["errors"].extend(self.validation_result.errors)
                return result

        if package:
            try:
                result["zip"] = self.output_zip = Packager(self.taxonomy_key).package(
                    str(destination), str(archive), self.entity_identifier
                )
            except (OSError, ValueError) as exc:
                result["errors"].append(f"ZIP — {exc}")
        result["success"] = not result["errors"]
        return result

    def _read_source(self):
        auto = AutoMapper(self.excel_path)
        if self.mapping_sheet not in auto.wb.sheetnames and auto.is_structured_format():
            data = auto.auto_map(self.fiscal_year, self.taxonomy["default_currency"])
            self.auto_result = data
            self.mapping_result = data.mapping_result
            self.company_info, self.notes = data.company_info, data.notes
            contexts, units = data.context_defs, data.unit_defs
        else:
            mapper = Mapper(self.excel_path, self.mapping_sheet, workbook=auto.wb)
            self.mapping_result = mapper.read_mapping()
            contexts = mapper.read_contexts_sheet(self.contexts_sheet)
            units = mapper.read_units_sheet(self.units_sheet)
        if self.mapping_result.errors:
            return
        self.context_builder = ContextBuilder(self.taxonomy_key)
        self.context_builder.build_from_mapping(
            self.mapping_result.contexts_needed,
            self.mapping_result.units_needed,
            contexts,
            units,
            self.entity_identifier,
            self.entity_scheme,
            self.fiscal_year,
        )
        defined = self.context_builder.contexts.values()
        identifiers = {c.entity_identifier for c in defined}
        if len(identifiers) > 1:
            raise ValueError("U izveštaju postoji više identifikatora. Odaberite jedan entitet.")
        if identifiers:
            self.entity_identifier = identifiers.pop()
            self.fiscal_year = max(c.end_date or c.instant_date for c in defined)[:4]

    def _check_concepts(self):
        for entry in self.mapping_result.entries:
            prefix, _, name = entry.concept.partition(":")
            if prefix not in self.taxonomy["namespaces"] or not name:
                raise ValueError(
                    f"{entry.concept} ne pripada profilu {self.taxonomy_key}. Proverite mapiranje."
                )

    def _render_xhtml(self) -> str:
        """Generiše XHTML iz Jinja2 šablona."""
        env = Environment(
            loader=FileSystemLoader(self.template_dir),
            autoescape=select_autoescape(["xhtml", "html"]),
            trim_blocks=True,
            lstrip_blocks=True,
        )

        template = env.get_template("report_template.xhtml")

        # Pripremi podatke za šablon
        ctx_data = self.context_builder.to_template_context()

        # Mapiranje entries u dict za šablon
        facts = []
        for entry in self.mapping_result.entries:
            # Odredi tip fakta (nonFraction vs nonNumeric)
            is_numeric = isinstance(entry.raw_value, Decimal)

            facts.append(
                {
                    "name": entry.concept,
                    "ctx": entry.context,
                    "unit": entry.unit,
                    "decimals": entry.decimals if entry.decimals is not None else 0,
                    "scale": entry.scale if entry.scale is not None else 0,
                    "sign": entry.sign,
                    "format": entry.format,
                    "display": entry.display_value,
                    "is_numeric": is_numeric,
                    "section": getattr(entry, "section", ""),
                    "label": getattr(entry, "label", "") or entry.concept,
                }
            )

        # Taxonomy namespaces
        namespaces = self.taxonomy["namespaces"]

        return template.render(
            facts=facts,
            contexts=ctx_data["contexts"],
            units=ctx_data["units"],
            taxonomy=self.taxonomy,
            taxonomy_key=self.taxonomy_key,
            namespaces=namespaces,
            schema_ref=self.taxonomy["schema_ref"],
            ixt_namespace=self.taxonomy["ixt_namespace"],
            entity_identifier=self.entity_identifier,
            entity_scheme=self.entity_scheme or self.taxonomy["lei_scheme"],
            fiscal_year=self.fiscal_year,
            company_info=self.company_info,
            notes=self.notes,
            generated_at=datetime.now().strftime("%Y-%m-%dT%H:%M:%S"),
            generator=f"{NAME} v{VERSION}",
            author=AUTHOR,
            company=COMPANY,
        )


def convert(
    excel_path: str,
    output_path: str = "report.xhtml",
    taxonomy: str = "esef",
    validate: bool = True,
    package: bool = False,
    zip_path: str | None = None,
    mapping_sheet: str = "mapping",
    entity_identifier: str = "LEI_PLACEHOLDER",
    fiscal_year: str = "2025",
    validate_mode: str = "arelle",
) -> dict:
    """
    Convenience funkcija — jedan poziv za konverziju.

    Args:
        excel_path: putanja do Excel fajla sa mapping sheetom
        output_path: izlazni XHTML
        taxonomy: taksonomija (esef, ifrs, us-gaap, hmrc, sbs)
        validate: da li validira
        package: da li pakuje u ZIP
        zip_path: putanja za ZIP
        mapping_sheet: ime mapping sheeta u workbook-u
        entity_identifier: LEI ili drugi identifikator
        fiscal_year: fiskalna godina
        validate_mode: "structural" ili "arelle"

    Returns:
        dict sa statusom konverzije
    """
    conv = Converter(
        excel_path=excel_path,
        taxonomy=taxonomy,
        mapping_sheet=mapping_sheet,
        entity_identifier=entity_identifier,
        fiscal_year=fiscal_year,
    )
    return conv.convert(
        output_path=output_path,
        validate=validate,
        package=package,
        zip_path=zip_path,
        validate_mode=validate_mode,
    )
