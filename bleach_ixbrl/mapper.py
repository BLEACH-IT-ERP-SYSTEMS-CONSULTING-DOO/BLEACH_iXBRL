"""
Mapper — čita mapping tabelu iz Excel workbook-a.

Očekivani format mapping sheeta (u istom workbook-u):
    Kolone: sheet | cell | concept | context | unit | decimals | scale | sign | format

Alternativno, može se proslediti poseban Excel/CSV fajl sa istom strukturom.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from .excel_reader import load_workbook as _load_workbook
from .numbers import amount, display_amount


@dataclass
class MappingEntry:
    """Jedan red iz mapping tabele — jedna ćelija → jedan XBRL fakt."""

    sheet: str
    cell: str
    concept: str  # QName, npr. "ifrs-full:Revenue"
    context: str  # Context ID, npr. "FY2025"
    unit: str  # Unit ID, npr. "U-EUR"
    decimals: int | None = None  # npr. -3 za hiljade
    scale: int | None = None  # npr. 3 ako su vrednosti u hiljadama
    sign: str = ""  # "-" za negativne, "" pozitivne
    format: str = ""  # ixt transformacija, npr. "ixt:num-comma-decimal"
    raw_value: Any = None  # sirova vrednost iz ćelije
    display_value: str = ""  # formatirana vrednost za prikaz
    section: str = ""  # za auto-mapped: balance_sheet, income_statement, cash_flow
    label: str = ""  # display label (npr. ime konta za auto-mapped)


@dataclass
class MappingResult:
    """Rezultat mapiranja — lista entry-a + metapodaci."""

    entries: list[MappingEntry] = field(default_factory=list)
    contexts_needed: set[str] = field(default_factory=set)
    units_needed: set[str] = field(default_factory=set)
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


class Mapper:
    """Čita mapping tabelu i povezuje sa podacima iz Excel sheeta."""

    MAPPING_COLUMNS = [
        "sheet",
        "cell",
        "concept",
        "context",
        "unit",
        "decimals",
        "scale",
        "sign",
        "format",
    ]

    def __init__(self, workbook_path: str, mapping_sheet: str = "mapping", *, workbook=None):
        self.workbook_path = workbook_path
        self.mapping_sheet = mapping_sheet
        self.wb = workbook or _load_workbook(workbook_path, data_only=True)

    def read_mapping(self, mapping_sheet: str | None = None) -> MappingResult:
        """
        Čita mapping tabelu iz workbook-a.

        Mapping sheet mora imati header red sa kolonama:
            sheet | cell | concept | context | unit | decimals | scale | sign | format
        """
        sheet_name = mapping_sheet or self.mapping_sheet
        result = MappingResult()

        if sheet_name not in self.wb.sheetnames:
            result.errors.append(
                f"Mapping sheet '{sheet_name}' ne postoji u workbook-u. "
                f"Dostupni listovi: {', '.join(self.wb.sheetnames)}"
            )
            return result

        ws = self.wb[sheet_name]

        # Provera header-a
        headers = [cell.value for cell in next(ws.iter_rows(min_row=1, max_row=1))]
        header_lower = [str(h).lower().strip() if h else "" for h in headers]

        # Mapiraj kolone po imenu (fleksibilno redosled)
        col_map = {}
        for i, h in enumerate(header_lower):
            if h in self.MAPPING_COLUMNS:
                col_map[h] = i

        missing = set(self.MAPPING_COLUMNS) - set(col_map.keys())
        if missing:
            result.errors.append(
                f"Mapping sheet nedostaju kolone: {', '.join(sorted(missing))}. "
                f"Pronađeni: {', '.join(col_map.keys())}"
            )
            return result

        # Čitaj redove
        for row_idx, row in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            if all(v is None or v == "" for v in row):
                continue  # preskoči prazne redove

            def _get(col_name: str, default=None):
                idx = col_map.get(col_name)
                if idx is None or idx >= len(row):
                    return default
                val = row[idx]
                return val if val not in (None, "") else default

            sheet = str(_get("sheet", "")).strip()
            cell = str(_get("cell", "")).strip()
            concept = str(_get("concept", "")).strip()
            context = str(_get("context", "")).strip()
            unit = str(_get("unit", "")).strip()

            if not sheet or not cell or not concept or not context:
                result.errors.append(f"Red {row_idx}: nedostaje sheet/cell/concept/context")
                continue

            # Proveri da li sheet postoji
            if sheet not in self.wb.sheetnames:
                result.errors.append(f"Red {row_idx}: sheet '{sheet}' ne postoji u workbook-u")
                continue

            # Proveri da li ćelija postoji
            try:
                raw_value = self.wb[sheet][cell].value
            except (KeyError, ValueError) as e:
                result.errors.append(f"Red {row_idx}: ćelija '{cell}' u sheet-u '{sheet}' — {e}")
                continue

            if raw_value in (None, ""):
                result.errors.append(
                    f"Red {row_idx} — {sheet}!{cell} je prazna ili formula nema sačuvan rezultat."
                )
                continue

            sign = str(_get("sign", "")).strip()
            fmt = str(_get("format", "")).strip()
            try:
                if sign not in ("", "-"):
                    raise ValueError("Znak može biti samo minus ili prazno polje.")
                numeric = bool(
                    unit or "num-" in fmt or isinstance(raw_value, (int, float, Decimal))
                )
                if numeric:
                    if not unit:
                        raise ValueError("Nedostaje jedinica za broj.")
                    raw_value = amount(raw_value)
                    sign = "-" if sign or raw_value < 0 else ""
                    display = display_amount(raw_value, fmt)
                else:
                    if sign:
                        raise ValueError("Tekst ne može imati znak.")
                    display = str(raw_value)
                decimals = _get("decimals")
                scale = _get("scale")
                entry = MappingEntry(
                    sheet=sheet,
                    cell=cell,
                    concept=concept,
                    context=context,
                    unit=unit,
                    decimals=int(str(decimals)) if decimals is not None else None,
                    scale=int(str(scale)) if scale is not None else None,
                    sign=sign,
                    format=fmt,
                    raw_value=raw_value,
                    display_value=display,
                )
            except ValueError as exc:
                result.errors.append(f"Red {row_idx} — {exc}")
                continue

            result.entries.append(entry)
            result.contexts_needed.add(context)
            if unit:
                result.units_needed.add(unit)

        return result

    def _definitions(self, sheet: str) -> list[dict]:
        if sheet not in self.wb.sheetnames:
            return []
        rows = self.wb[sheet].iter_rows(values_only=True)
        headers = [str(value or "").lower().strip() for value in next(rows, ())]
        return [
            {key: value for key, value in zip(headers, row) if key and value not in (None, "")}
            for row in rows
            if any(value not in (None, "") for value in row)
        ]

    def read_contexts_sheet(self, contexts_sheet="contexts"):
        return self._definitions(contexts_sheet)

    def read_units_sheet(self, units_sheet="units"):
        return self._definitions(units_sheet)
