"""Explicit structural or Arelle validation. Never silently downgrade a check."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from xml.etree.ElementTree import ParseError

from defusedxml import ElementTree
from defusedxml.common import DefusedXmlException

from .arelle_engine import engine_version, run_arelle
from .taxonomy_config import get_taxonomy

NS = {
    "ix": "http://www.xbrl.org/2013/inlineXBRL",
    "xbrli": "http://www.xbrl.org/2003/instance",
    "link": "http://www.xbrl.org/2003/linkbase",
}
HREF = "{http://www.w3.org/1999/xlink}href"


@dataclass
class ValidationResult:
    valid: bool = False
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    info: list[str] = field(default_factory=list)
    method: str = "structural"


def _ids(root, kind, errors):
    items = root.findall(f".//ix:resources/xbrli:{kind}", NS)
    ids = {item.get("id") for item in items if item.get("id")}
    if len(ids) != len(items):
        errors.append(f"{kind} mora imati jedinstven id.")
    return ids


class Validator:
    def __init__(self, taxonomy_key: str = "esef"):
        self.taxonomy = get_taxonomy(taxonomy_key)

    def validate_structural(self, xhtml_path: str) -> ValidationResult:
        result = ValidationResult()
        try:
            root = ElementTree.parse(xhtml_path, forbid_dtd=True).getroot()
        except (ParseError, OSError, DefusedXmlException, ValueError) as exc:
            result.errors.append(f"XML greška — {exc}")
            return result
        if root.tag != "{http://www.w3.org/1999/xhtml}html":
            result.errors.append("Očekuje se XHTML dokument.")
        if not root.findall(".//ix:header", NS):
            result.errors.append("Nedostaje ix:header.")
        refs = root.findall(".//ix:header/ix:references/link:schemaRef", NS)
        if not refs or any(not ref.get(HREF) for ref in refs):
            result.errors.append("Nedostaje link:schemaRef sa adresom šeme.")
        contexts = _ids(root, "context", result.errors)
        units = _ids(root, "unit", result.errors)
        numbers = root.findall(".//ix:nonFraction", NS)
        facts = numbers + root.findall(".//ix:nonNumeric", NS) + root.findall(".//ix:fraction", NS)
        if not facts:
            result.errors.append("Dokument ne sadrži iXBRL fakte.")
        for fact in facts:
            name = fact.get("name")
            if not name:
                result.errors.append("Nedostaje naziv koncepta.")
            if fact.get("contextRef") not in contexts:
                result.errors.append(f"{name} — nepoznat contextRef.")
            if fact.tag != "{" + NS["ix"] + "}nonNumeric" and fact.get("unitRef") not in units:
                result.errors.append(f"{name} — nepoznat unitRef.")
            if fact.get("sign", "-") != "-":
                result.errors.append(f"{name} — nedozvoljen znak.")
        result.info.append(
            f"Fakti {len(facts)} · Konteksti {len(contexts)} · Jedinice {len(units)}"
        )
        result.valid = not result.errors
        return result

    def validate_with_arelle(self, xhtml_path: str) -> ValidationResult:
        result = self.validate_structural(xhtml_path)
        if not result.valid:
            result.info.append("Arelle nije pokrenut zbog strukturnih grešaka.")
            return result
        result.valid = False
        schema = self.taxonomy["schema_ref"]
        try:
            root = ElementTree.parse(xhtml_path, forbid_dtd=True).getroot()
            # Never let an uploaded document select a filesystem path or network endpoint.
            for node in root.iter():
                for attribute, value in node.attrib.items():
                    if attribute == HREF and (
                        value != schema or node.tag != "{" + NS["link"] + "}schemaRef"
                    ):
                        raise ValueError(f"Za ovaj profil podržana je samo šema {schema}")
                    if attribute in (
                        "{http://www.w3.org/XML/1998/namespace}base",
                        "{http://www.w3.org/2001/XMLSchema-instance}schemaLocation",
                    ):
                        raise ValueError("Spoljne reference u dokumentu nisu podržane.")
            result.method = "arelle"
            result.info.append(f"Arelle {engine_version()} · XBRL 2.1 / Inline XBRL")
            result.errors, result.warnings = run_arelle(Path(xhtml_path), schema)
        except Exception as exc:
            result.errors.append(f"Arelle — {exc}")
        result.valid = not result.errors
        return result

    def validate(self, xhtml_path: str, mode: str = "arelle") -> ValidationResult:
        if mode == "structural":
            return self.validate_structural(xhtml_path)
        if mode == "arelle":
            return self.validate_with_arelle(xhtml_path)
        raise ValueError("Nepoznata metoda validacije.")
