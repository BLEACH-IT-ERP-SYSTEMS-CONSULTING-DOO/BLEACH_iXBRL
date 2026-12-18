"""
Taxonomy konfiguracije za BLEACH iXBRL.

Svaka taksonomija definiše:
  - schemaRef URL (link do .xsd fajla)
  - namespace prefix → URI mapping
  - default unit
  - disclosure system za Arelle
  - LEI scheme URI
"""

TAXONOMIES = {
    "esef": {
        "name": "ESEF (European Single Electronic Format)",
        "disclosure_system": "esef",
        "schema_ref": "https://xbrl.ifrs.org/taxonomy/2024-03-27/full_ifrs/full_ifrs-cor_2024-03-27.xsd",
        "namespaces": {
            "ifrs-full": "https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full",
        },
        "default_unit": "U-EUR",
        "default_currency": "EUR",
        "lei_scheme": "http://standards.iso.org/iso/17442",
        "ixt_namespace": "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12",
        "requires_extension": True,
        "requires_anchoring": True,
        "package_structure": "esef",
    },
    "ifrs": {
        "name": "IFRS (International Financial Reporting Standards)",
        "disclosure_system": "ifrs",
        "schema_ref": "https://xbrl.ifrs.org/taxonomy/2024-03-27/full_ifrs/full_ifrs-cor_2024-03-27.xsd",
        "namespaces": {
            "ifrs-full": "https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full",
        },
        "default_unit": "U-EUR",
        "default_currency": "EUR",
        "lei_scheme": "http://standards.iso.org/iso/17442",
        "ixt_namespace": "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12",
        "requires_extension": False,
        "requires_anchoring": False,
        "package_structure": "generic",
    },
    "us-gaap": {
        "name": "US GAAP (SEC Filing)",
        "disclosure_system": "us-gaap",
        "schema_ref": "https://xbrl.fasb.org/us-gaap/2024/elts/us-gaap-2024.xsd",
        "namespaces": {
            "us-gaap": "http://fasb.org/us-gaap/2024",
        },
        "default_unit": "U-USD",
        "default_currency": "USD",
        "lei_scheme": "http://standards.iso.org/iso/17442",
        "ixt_namespace": "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12",
        "requires_extension": False,
        "requires_anchoring": False,
        "package_structure": "generic",
    },
    "hmrc": {
        "name": "HMRC (UK Companies House / HMRC)",
        "disclosure_system": "uk-gaap",
        "schema_ref": "https://xbrl.frc.org.uk/fr/2024-01-01/core/frc-core-2024-01-01.xsd",
        "namespaces": {
            "core-gaap": "http://xbrl.frc.org.uk/fr/2024-01-01/core",
        },
        "default_unit": "U-GBP",
        "default_currency": "GBP",
        "lei_scheme": "http://standards.iso.org/iso/17442",
        "ixt_namespace": "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12",
        "requires_extension": False,
        "requires_anchoring": False,
        "package_structure": "generic",
    },
    "sbs": {
        "name": "SBS (Serbian Business Registers Agency / APR)",
        "disclosure_system": "ifrs",
        "schema_ref": "https://xbrl.ifrs.org/taxonomy/2024-03-27/full_ifrs/full_ifrs-cor_2024-03-27.xsd",
        "namespaces": {
            "ifrs-full": "https://xbrl.ifrs.org/taxonomy/2024-03-27/ifrs-full",
        },
        "default_unit": "U-RSD",
        "default_currency": "RSD",
        "lei_scheme": "http://standards.iso.org/iso/17442",
        "ixt_namespace": "http://www.xbrl.org/inlineXBRL/transformation/2020-02-12",
        "requires_extension": False,
        "requires_anchoring": False,
        "package_structure": "generic",
    },
}


def get_taxonomy(taxonomy_key: str) -> dict:
    """Vraća konfiguraciju za traženu taksonomiju."""
    key = taxonomy_key.lower().strip()
    if key not in TAXONOMIES:
        raise ValueError(
            f"Nepoznata taksonomija: '{taxonomy_key}'. Dostupne: {', '.join(TAXONOMIES.keys())}"
        )
    return TAXONOMIES[key]


def list_taxonomies() -> list[dict]:
    """Vraća listu svih dostupnih taksonomija."""
    return [
        {"key": k, "name": v["name"], "default_currency": v["default_currency"]}
        for k, v in TAXONOMIES.items()
    ]
