#!/usr/bin/env python
"""
BLEACH iXBRL — Command Line Interface

Usage:
    python cli.py convert <excel_file> [--output report.xhtml] [--taxonomy esef]
    python cli.py validate <xhtml_file> [--taxonomy esef]
    python cli.py package <xhtml_file> --lei <lei> [--output report.zip] [--taxonomy esef]
    python cli.py taxonomies
    python cli.py mapping-template <output_file>

Examples:
    # Konverzija sa ESEF validacijom i pakovanjem
    python cli.py convert examples/bilans_2025.xlsx --output report.xhtml --taxonomy esef --validate --package

    # Samo validacija postojećeg XHTML-a
    python cli.py validate report.xhtml --taxonomy esef

    # Lista taksonomija
    python cli.py taxonomies
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from bleach_ixbrl.converter import convert
from bleach_ixbrl.packager import Packager
from bleach_ixbrl.taxonomy_config import list_taxonomies
from bleach_ixbrl.validator import Validator
from bleach_ixbrl.workbook import create_template


def cmd_convert(args):
    """Konvertuje Excel → iXBRL."""
    print(f"\n{'=' * 60}")
    print("BLEACH iXBRL — Excel → iXBRL Converter")
    print(f"{'=' * 60}")
    print(f"  Excel:     {args.excel}")
    print(f"  Taxonomy:  {args.taxonomy}")
    print(f"  Output:    {args.output}")
    print(f"  Validate:  {args.validate}")
    print(f"  Val.Mode:  {args.validate_mode}")
    print(f"  Package:   {args.package}")
    print(f"  Entity:    {args.entity}")
    print(f"  FY:        {args.fiscal_year}")
    print(f"{'=' * 60}\n")

    result = convert(
        excel_path=args.excel,
        output_path=args.output,
        taxonomy=args.taxonomy,
        validate=args.validate,
        package=args.package,
        zip_path=args.zip,
        mapping_sheet=args.mapping_sheet,
        entity_identifier=args.entity,
        fiscal_year=args.fiscal_year,
        validate_mode=args.validate_mode,
    )

    # Print rezultat
    print(f"Facts:      {result['facts_count']}")
    print(f"Contexts:   {result['contexts_count']}")
    print(f"Units:      {result['units_count']}")
    print(f"XHTML:      {result.get('xhtml', 'N/A')}")

    if result.get("zip"):
        print(f"ZIP:        {result['zip']}")

    if result.get("validation"):
        v = result["validation"]
        print(f"\n--- Validacija ({v['method']}) ---")
        print(f"  Status: {'✓ VALID' if v['valid'] else '✗ INVALID'}")
        if v["errors"]:
            print(f"  Errors ({len(v['errors'])}):")
            for e in v["errors"][:20]:
                print(f"    ✗ {e}")
        if v["warnings"]:
            print(f"  Warnings ({len(v['warnings'])}):")
            for w in v["warnings"][:10]:
                print(f"    ⚠ {w}")
        if v["info"]:
            print("  Info:")
            for i in v["info"][:10]:
                print(f"    ℹ {i}")

    if result["errors"]:
        print(f"\n❌ Konverzija završena sa {len(result['errors'])} grešaka")
        for e in result["errors"]:
            print(f"  ✗ {e}")
        sys.exit(1)
    else:
        print("\n✅ Konverzija uspešna!")

    return result


def cmd_validate(args):
    """Validira postojeći iXBRL dokument."""
    print(f"\n{'=' * 60}")
    print("BLEACH iXBRL — Validator")
    print(f"{'=' * 60}")
    print(f"  File:      {args.xhtml}")
    print(f"  Taxonomy:  {args.taxonomy}")
    print(f"{'=' * 60}\n")

    validator = Validator(args.taxonomy)
    result = validator.validate(args.xhtml, args.validate_mode)

    print(f"Method:     {result.method}")
    print(f"Status:     {'✓ VALID' if result.valid else '✗ INVALID'}")

    if result.errors:
        print(f"\nErrors ({len(result.errors)}):")
        for e in result.errors:
            print(f"  ✗ {e}")

    if result.warnings:
        print(f"\nWarnings ({len(result.warnings)}):")
        for w in result.warnings:
            print(f"  ⚠ {w}")

    if result.info:
        print("\nInfo:")
        for i in result.info:
            print(f"  ℹ {i}")

    if not result.valid:
        sys.exit(1)
    print("\n✅ Dokument je validan!")


def cmd_package(args):
    """Pakuje XHTML u report package ZIP."""
    print(f"\n{'=' * 60}")
    print("BLEACH iXBRL — Packager")
    print(f"{'=' * 60}")
    print(f"  XHTML:     {args.xhtml}")
    print(f"  LEI:       {args.lei}")
    print(f"  Output:    {args.output}")
    print(f"  Taxonomy:  {args.taxonomy}")
    print(f"{'=' * 60}\n")

    output = args.output or args.xhtml.rsplit(".", 1)[0] + ".zip"

    packager = Packager(args.taxonomy)
    result = packager.package(
        xhtml_path=args.xhtml,
        output_zip=output,
        lei=args.lei,
    )

    print(f"✅ Package kreiran: {result}")


def cmd_taxonomies(args):
    """Lista dostupnih taksonomija."""
    print(f"\n{'=' * 60}")
    print("BLEACH iXBRL — Dostupne taksonomije")
    print(f"{'=' * 60}\n")
    for t in list_taxonomies():
        print(f"  {t['key']:12s}  {t['name']:50s}  Currency: {t['default_currency']}")
    print()


def cmd_mapping_template(args):
    """Generiše template Excel sa mapping sheetom."""
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    create_template(args.output)
    print(f"✅ Template kreiran: {args.output}")
    print("   Sheets: mapping, contexts, units, bilans")


def main():
    parser = argparse.ArgumentParser(
        prog="bleach-ixbrl",
        description="BLEACH iXBRL — Excel → iXBRL Conversion Pipeline",
    )
    subparsers = parser.add_subparsers(dest="command", help="Komande")

    # convert
    p_conv = subparsers.add_parser("convert", help="Konvertuj Excel → iXBRL")
    p_conv.add_argument("excel", help="Putanja do Excel fajla")
    p_conv.add_argument("--output", "-o", default="report.xhtml", help="Izlazni XHTML")
    p_conv.add_argument(
        "--taxonomy",
        "-t",
        default="esef",
        help="Taksonomija (esef, ifrs, us-gaap, hmrc, sbs)",
    )
    p_conv.add_argument("--validate", "-v", action="store_true", help="Validiraj nakon konverzije")
    p_conv.add_argument(
        "--validate-mode",
        default="arelle",
        choices=["structural", "arelle"],
        help="Režim validacije (default: arelle)",
    )
    p_conv.add_argument("--package", "-p", action="store_true", help="Pakuj u ZIP")
    p_conv.add_argument("--zip", default=None, help="Putanja za ZIP")
    p_conv.add_argument("--mapping-sheet", default="mapping", help="Ime mapping sheeta")
    p_conv.add_argument("--entity", default="LEI_PLACEHOLDER", help="Entity identifier (LEI)")
    p_conv.add_argument("--fiscal-year", default="2025", help="Fiskalna godina")
    p_conv.set_defaults(func=cmd_convert)

    # validate
    p_val = subparsers.add_parser("validate", help="Validiraj iXBRL dokument")
    p_val.add_argument("xhtml", help="Putanja do XHTML fajla")
    p_val.add_argument("--taxonomy", "-t", default="esef", help="Taksonomija")
    p_val.add_argument("--validate-mode", choices=["structural", "arelle"], default="arelle")
    p_val.set_defaults(func=cmd_validate)

    # package
    p_pkg = subparsers.add_parser("package", help="Pakuj XHTML u report package ZIP")
    p_pkg.add_argument("xhtml", help="Putanja do XHTML fajla")
    p_pkg.add_argument("--lei", default="LEI_PLACEHOLDER", help="LEI identifikator")
    p_pkg.add_argument("--output", "-o", default=None, help="Izlazni ZIP")
    p_pkg.add_argument("--taxonomy", "-t", default="esef", help="Taksonomija")
    p_pkg.set_defaults(func=cmd_package)

    # taxonomies
    p_tax = subparsers.add_parser("taxonomies", help="Lista taksonomija")
    p_tax.set_defaults(func=cmd_taxonomies)

    # mapping-template
    p_tpl = subparsers.add_parser(
        "mapping-template", help="Generiši template Excel sa mapping sheetom"
    )
    p_tpl.add_argument("output", help="Izlazni Excel fajl")
    p_tpl.set_defaults(func=cmd_mapping_template)

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        sys.exit(1)

    try:
        args.func(args)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.stdout.reconfigure(errors="replace")
    main()
