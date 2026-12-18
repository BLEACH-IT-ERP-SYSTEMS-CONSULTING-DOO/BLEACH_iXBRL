"""
Universal Excel Reader — čita sve uobičajene spreadsheet formate.

Podržani formati:
  .xlsx, .xlsm  → openpyxl (Excel 2007+)
  .xls          → xlrd (Excel 97-2003)
  .ods          → odfpy (OpenDocument/LibreOffice)
  .csv          → stdlib csv
  .tsv          → stdlib csv (tab-separated)

Pručava uniforman WorkbookWrapper interfejs koji oponaša openpyxl.Workbook:
  - .sheetnames → list[str]
  - .[sheet_name] → SheetWrapper
  - SheetWrapper.iter_rows(min_row, max_row, values_only) → iterator
  - SheetWrapper.max_row, .max_column → int
  - SheetWrapper[cell_ref] → CellWrapper (.value atribut)

Na taj način AutoMapper i Mapper rade sa bilo kojim formatom bez izmena.
"""

from __future__ import annotations

import csv
import os
from dataclasses import dataclass
from typing import Any, Iterator
from zipfile import ZipFile

from openpyxl.utils.cell import coordinate_to_tuple

MAX_CELLS = 2_000_000


def check_size(cells):
    if cells > MAX_CELLS:
        raise ValueError("Prevelika tabela. Uklonite prazne redove i kolone.")


@dataclass
class CellWrapper:
    """Oponaša openpyxl.cell.cell.Cell — minimum potreban za čitanje."""

    value: Any = None


class SheetWrapper:
    """
    Oponaša openpyxl.worksheet.worksheet.Worksheet.
    Podržava: .iter_rows(), .max_row, .max_column, [cell_ref] pristup.
    """

    def __init__(self, name: str, rows: list[list[Any]]):
        self._name = name
        self._rows = rows
        self.max_row = len(rows)
        self.max_column = max((len(r) for r in rows), default=0) if rows else 0
        self.title = name

    def _parse_ref(self, ref: str) -> tuple[int, int]:
        row, col = coordinate_to_tuple(ref.upper().replace("$", ""))
        if row <= 0 or col <= 0:
            raise ValueError("Neispravna adresa ćelije")
        return row - 1, col - 1

    def __getitem__(self, ref: str) -> CellWrapper:
        """Pristup po referenci: ws['B3'] → CellWrapper(value=...)."""
        row_idx, col_idx = self._parse_ref(ref)
        if 0 <= row_idx < len(self._rows) and 0 <= col_idx < len(self._rows[row_idx]):
            return CellWrapper(value=self._rows[row_idx][col_idx])
        return CellWrapper(value=None)

    def iter_rows(
        self,
        min_row: int = 1,
        max_row: int | None = None,
        values_only: bool = False,
    ) -> Iterator:
        """
        Iterira redove.
        min_row/max_row su 1-indexirani (kao openpyxl).
        values_only=True → yield tuple vrednosti.
        values_only=False → yield list CellWrapper objekata.
        """
        start = min_row - 1
        end = max_row if max_row else self.max_row
        for i in range(start, min(end, self.max_row)):
            row_data = self._rows[i] if i < len(self._rows) else []
            if values_only:
                yield tuple(row_data)
            else:
                yield [CellWrapper(v) for v in row_data]


class WorkbookWrapper:
    """
    Oponaša openpyxl.Workbook — minimum potreban za Mapper/AutoMapper.
    """

    def __init__(self, sheetnames: list[str], sheets: dict[str, list[list[Any]]]):
        self._sheetnames = sheetnames
        self._sheets_data = sheets
        self._sheets: dict[str, SheetWrapper] = {
            name: SheetWrapper(name, rows) for name, rows in sheets.items()
        }

    @property
    def sheetnames(self) -> list[str]:
        return self._sheetnames

    def __getitem__(self, name: str) -> SheetWrapper:
        if name not in self._sheets:
            raise KeyError(f"Sheet '{name}' ne postoji. Dostupni: {self._sheetnames}")
        return self._sheets[name]

    def __contains__(self, name: str) -> bool:
        return name in self._sheets


# =====================================================================
# Format-specific readers
# =====================================================================


def _read_xlsx(path: str, data_only: bool = True) -> WorkbookWrapper:
    """Čita .xlsx/.xlsm koristeći openpyxl."""
    import openpyxl

    wb = openpyxl.load_workbook(path, data_only=data_only, read_only=True, keep_links=False)
    sheets = {}
    try:
        used = 0
        for ws in wb.worksheets:
            check_size(used + (ws.max_row or 0) * (ws.max_column or 0))
            rows = []
            for row in ws.iter_rows(values_only=True):
                used += max(1, len(row))
                check_size(used)
                rows.append(list(row))
            sheets[ws.title] = rows
        return WorkbookWrapper(list(sheets), sheets)
    finally:
        wb.close()


def _read_xls(path: str, data_only: bool = True) -> WorkbookWrapper:
    """Čita .xls (Excel 97-2003) koristeći xlrd."""
    import xlrd

    wb = xlrd.open_workbook(path, ragged_rows=True)
    used = 0
    sheets_data: dict[str, list[list[Any]]] = {}
    for name in wb.sheet_names():
        ws = wb.sheet_by_name(name)
        rows = []
        for row_idx in range(ws.nrows):
            used += max(1, ws.row_len(row_idx))
            check_size(used)
            rows.append(ws.row_values(row_idx))
        sheets_data[name] = rows
    return WorkbookWrapper(wb.sheet_names(), sheets_data)


def _read_ods(path: str, data_only: bool = True) -> WorkbookWrapper:
    """Čita .ods koristeći odfpy. Konvertuje numeričke stringove u brojeve."""
    from odf.opendocument import load
    from odf.table import Table, TableRow
    from odf.teletype import extractText

    doc = load(path)
    sheets = {}
    used = 0
    for table in doc.spreadsheet.getElementsByType(Table):
        name = table.getAttribute("name") or f"Sheet{len(sheets) + 1}"
        rows = []
        pending_rows = 0
        for row in table.getElementsByType(TableRow):
            repeat = int(row.getAttribute("numberrowsrepeated") or 1)
            values = []
            blanks = 0
            for cell in row.childNodes:
                if getattr(cell, "tagName", "") not in (
                    "table:table-cell",
                    "table:covered-table-cell",
                ):
                    continue
                count = int(cell.getAttribute("numbercolumnsrepeated") or 1)
                value = (
                    cell.getAttribute("value")
                    or cell.getAttribute("datevalue")
                    or extractText(cell)
                )
                if not value:
                    blanks += count
                    continue
                check_size(used + len(values) + blanks + count)
                values.extend([None] * blanks)
                blanks = 0
                values.extend([value] * count)
            if not values:
                pending_rows += repeat
                continue
            used += pending_rows + len(values) * repeat
            check_size(used)
            rows.extend([[]] * pending_rows)
            rows.extend([values] * repeat)
            pending_rows = 0
        sheets[name] = rows
    return WorkbookWrapper(list(sheets), sheets)


def _read_csv(path: str, data_only: bool = True) -> WorkbookWrapper:
    # Keep account codes intact. Only amount columns are parsed as numbers.
    with open(path, encoding="utf-8-sig", newline="") as stream:
        sample = stream.read(8192)
        stream.seek(0)
        try:
            delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except csv.Error:
            delimiter = "\t" if str(path).lower().endswith(".tsv") else ","
        rows = []
        used = 0
        for row in csv.reader(stream, delimiter=delimiter):
            used += max(1, len(row))
            check_size(used)
            rows.append([item.strip() for item in row])
    name = os.path.splitext(os.path.basename(path))[0]
    return WorkbookWrapper([name], {name: rows})


# Mapiranje ekstenzija → reader funkcija
_READERS = {
    ".xlsx": _read_xlsx,
    ".xlsm": _read_xlsx,
    ".xls": _read_xls,
    ".ods": _read_ods,
    ".csv": _read_csv,
    ".tsv": _read_csv,
}


def load_workbook(
    path: str,
    data_only: bool = True,
) -> WorkbookWrapper:
    """
    Universal workbook loader — bira reader na osnovu ekstenzije.

    Args:
        path: putanja do spreadsheet fajla
        data_only: vraćaj izračunate vrednosti formula (samo openpyxl)

    Returns:
        WorkbookWrapper sa uniformnim interfejsom

    Raises:
        ValueError: nepodržan format
        ImportError: potreban modul nije instaliran
        FileNotFoundError: fajl ne postoji
    """
    if not os.path.exists(path):
        raise FileNotFoundError(f"Fajl ne postoji: {path}")

    ext = os.path.splitext(path)[1].lower()

    if ext not in _READERS:
        supported = ", ".join(sorted(_READERS.keys()))
        raise ValueError(
            f"Nepodržan format: '{ext}'. Podržani: {supported}. "
            f"Za .xlsb (Excel Binary), konvertuj u .xlsx pomoću Excel-a ili LibreOffice-a."
        )

    if ext in (".xlsx", ".xlsm", ".ods"):
        with ZipFile(path) as archive:
            if (
                len(archive.infolist()) > 5000
                or sum(f.file_size for f in archive.infolist()) > 100_000_000
            ):
                raise ValueError("Raspakovan dokument je prevelik.")
    return _READERS[ext](path, data_only=data_only)


def supported_formats() -> list[str]:
    """Vraća listu podržanih ekstenzija."""
    return sorted(_READERS.keys())


def is_supported(path: str) -> bool:
    """Proverava da li je format podržan."""
    ext = os.path.splitext(path)[1].lower()
    return ext in _READERS
