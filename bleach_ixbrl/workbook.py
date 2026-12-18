"""Shared Excel template for CLI and desktop."""


def create_template(destination):
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = openpyxl.Workbook()

    # Mapping sheet
    ws = wb.active
    ws.title = "mapping"
    headers = [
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
    header_fill = PatternFill(start_color="003366", end_color="003366", fill_type="solid")
    header_font = Font(color="FFFFFF", bold=True, size=11)

    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")

    examples = [
        [
            "bilans",
            "B3",
            "ifrs-full:Revenue",
            "FY2025",
            "U-EUR",
            0,
            0,
            "",
            "ixt:num-comma-decimal",
        ],
        [
            "bilans",
            "B4",
            "ifrs-full:CostOfSales",
            "FY2025",
            "U-EUR",
            0,
            0,
            "-",
            "ixt:num-comma-decimal",
        ],
        [
            "bilans",
            "B5",
            "ifrs-full:ProfitLoss",
            "FY2025",
            "U-EUR",
            0,
            0,
            "",
            "ixt:num-comma-decimal",
        ],
        [
            "bilans",
            "B8",
            "ifrs-full:Assets",
            "BS-2025",
            "U-EUR",
            0,
            0,
            "",
            "ixt:num-comma-decimal",
        ],
        [
            "bilans",
            "B9",
            "ifrs-full:Liabilities",
            "BS-2025",
            "U-EUR",
            0,
            0,
            "",
            "ixt:num-comma-decimal",
        ],
    ]
    for row_idx, row_data in enumerate(examples, 2):
        for col_idx, val in enumerate(row_data, 1):
            ws.cell(row=row_idx, column=col_idx, value=val)

    widths = [12, 8, 35, 12, 10, 10, 8, 8, 25]
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[chr(64 + i)].width = w

    # Contexts sheet
    ws2 = wb.create_sheet("contexts")
    ctx_headers = [
        "context_id",
        "entity_identifier",
        "entity_scheme",
        "period_type",
        "start_date",
        "end_date/instant",
        "segment",
    ]
    for col, header in enumerate(ctx_headers, 1):
        cell = ws2.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
    ctx_examples = [
        [
            "FY2025",
            "LEI_PLACEHOLDER",
            "http://standards.iso.org/iso/17442",
            "duration",
            "2025-01-01",
            "2025-12-31",
            "",
        ],
        [
            "BS-2025",
            "LEI_PLACEHOLDER",
            "http://standards.iso.org/iso/17442",
            "instant",
            "",
            "2025-12-31",
            "",
        ],
    ]
    for row_idx, row_data in enumerate(ctx_examples, 2):
        for col_idx, val in enumerate(row_data, 1):
            ws2.cell(row=row_idx, column=col_idx, value=val)

    # Units sheet
    ws3 = wb.create_sheet("units")
    u_headers = ["unit_id", "measure", "numerator", "denominator"]
    for col, header in enumerate(u_headers, 1):
        cell = ws3.cell(row=1, column=col, value=header)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center")
    u_examples = [
        ["U-EUR", "iso4217:EUR", "", ""],
        ["U-USD", "iso4217:USD", "", ""],
        ["U-shares", "xbrli:shares", "", ""],
        ["U-pure", "xbrli:pure", "", ""],
    ]
    for row_idx, row_data in enumerate(u_examples, 2):
        for col_idx, val in enumerate(row_data, 1):
            ws3.cell(row=row_idx, column=col_idx, value=val)

    # Data sheet
    ws4 = wb.create_sheet("bilans")
    ws4["A1"] = "Financial Report 2025 (primer)"
    ws4["A1"].font = Font(bold=True, size=14)
    ws4["A3"] = "Revenue"
    ws4["B3"] = 5000000
    ws4["A4"] = "Cost of Sales"
    ws4["B4"] = -3000000
    ws4["A5"] = "Profit/Loss"
    ws4["B5"] = 2000000
    ws4["A8"] = "Total Assets"
    ws4["B8"] = 15000000
    ws4["A9"] = "Total Liabilities"
    ws4["B9"] = 7000000
    ws4.column_dimensions["A"].width = 30
    ws4.column_dimensions["B"].width = 18

    wb.save(destination)
