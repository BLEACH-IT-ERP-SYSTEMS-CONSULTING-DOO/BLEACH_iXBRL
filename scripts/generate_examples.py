"""Regenerate the equivalent six-format QA dataset from synthetic amounts."""

from __future__ import annotations

import csv
import sys
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import openpyxl
import xlwt
from odf.opendocument import OpenDocumentSpreadsheet
from odf.table import Table, TableCell, TableRow
from odf.text import P
from openpyxl.styles import Font, PatternFill

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bleach_ixbrl.auto_mapper import BUILTIN_CONCEPTS, INSTANT_CONCEPTS  # noqa: E402

ROWS = [
    ["Account Code", "Account Name", "Current Year", "Previous Year"],
    ["001", "Revenue from sales", 1234.56, 1000.05],
    ["002", "Revenue from services", 15.44, 99.95],
    ["003", "Cost of sales", -800.25, -700],
    ["004", "Net profit", 449.75, 400],
    ["005", "Cash and cash equivalents", 500.5, 0],
]
EXAMPLES = ROOT / "examples"


def write_xlsx():
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "Accounts"
    for row in ROWS:
        sheet.append(row)
    for cell in sheet[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = PatternFill("solid", fgColor="125557")
        sheet.column_dimensions[cell.column_letter].width = 28
    sheet.freeze_panes = "B2"
    stream = BytesIO()
    book.save(stream)
    (EXAMPLES / "accounts.xlsx").write_bytes(stream.getvalue())
    # Real macro-enabled workbook content type, intentionally no VBA payload.
    with (
        ZipFile(stream) as source,
        ZipFile(EXAMPLES / "accounts.xlsm", "w", ZIP_DEFLATED) as target,
    ):
        for name in source.namelist():
            data = source.read(name)
            if name == "[Content_Types].xml":
                data = data.replace(
                    b"application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml",
                    b"application/vnd.ms-excel.sheet.macroEnabled.main+xml",
                )
            target.writestr(name, data)


def write_xls():
    book = xlwt.Workbook()
    sheet = book.add_sheet("Accounts")
    for i, row in enumerate(ROWS):
        for j, value in enumerate(row):
            sheet.col(j).width = 28 * 256
            sheet.write(i, j, value)
    book.save(str(EXAMPLES / "accounts.xls"))


def write_ods():
    document = OpenDocumentSpreadsheet()
    sheet = Table(name="Accounts")
    document.spreadsheet.addElement(sheet)
    for row in ROWS:
        line = TableRow()
        for value in row:
            if isinstance(value, str):
                cell = TableCell(valuetype="string")
            else:
                cell = TableCell(valuetype="float", value=value)
            cell.addElement(P(text=str(value)))
            line.addElement(cell)
        sheet.addElement(line)
    document.save(str(EXAMPLES / "accounts.ods"))


def write_text():
    for extension, separator in (("csv", ";"), ("tsv", "\t")):
        with (EXAMPLES / f"accounts.{extension}").open(
            "w", encoding="utf-8-sig", newline=""
        ) as stream:
            writer = csv.writer(stream, delimiter=separator, lineterminator="\n")
            for row in ROWS:
                fields = []
                for value in row:
                    if isinstance(value, str):
                        fields.append(value)
                    else:
                        text = f"{value:,.2f}"
                        fields.append(
                            text.translate(str.maketrans(".,", ",."))
                            if extension == "csv"
                            else text
                        )
                writer.writerow(fields)


def write_concepts():
    book = openpyxl.Workbook()
    book.remove(book.active)
    for tab, instant in (("Balance Sheet", True), ("Income Statement", False)):
        sheet = book.create_sheet(tab)
        sheet.append(ROWS[0])
        for i, (name, concept) in enumerate(sorted(BUILTIN_CONCEPTS.items()), 1):
            if (concept in INSTANT_CONCEPTS) == instant:
                sheet.append([f"{i:03}", name, i + 0.25, i - 0.5])
        sheet.column_dimensions["B"].width = 45
        for column in "ACD":
            sheet.column_dimensions[column].width = 18
        sheet.freeze_panes = "B2"
    book.save(EXAMPLES / "concepts.xlsx")


if __name__ == "__main__":
    write_xlsx()
    write_xls()
    write_ods()
    write_text()
    write_concepts()
