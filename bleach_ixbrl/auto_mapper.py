"""
AutoMapper — automatsko mapiranje strukturiranog Excel-a u iXBRL faktove.

Detektuje Excel format sa strukturiranim sheetovima (Company Info, Balance Sheet,
Income Statement, Cash Flow, Notes, Taxonomy Mapping) i automatski generiše
MappingEntry objekte, kontekste i jedinice.

Za razliku od Mapper klase (koji zahteva eksplicitni "mapping" sheet sa cell
referencama), AutoMapper radi sa pravim finansijskim izveštajima u Excel-u.

Podržani sheetovi:
  - Company Info: Field/Value kolone (entitet, fiskalna godina, valuta)
  - Balance Sheet / Income Statement / Cash Flow: Account Code/Name/Current/Previous
  - Taxonomy Mapping: Account Code → iXBRL Concept (opciono, dopunjuje built-in)
  - Notes: Note ID/Title/Text (tekstualne napomene)
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from .excel_reader import load_workbook as _load_workbook
from .mapper import MappingEntry, MappingResult
from .numbers import amount, display_amount

# Built-in mapiranje: ime konta (lowercase) → ifrs-full koncept
# Pokriva najčešće stavke iz finansijskih izveštaja
BUILTIN_CONCEPTS = {
    # === Balance Sheet — Assets ===
    "total assets": "ifrs-full:Assets",
    "total liabilities": "ifrs-full:Liabilities",
    "revenue": "ifrs-full:Revenue",
    "cost of sales": "ifrs-full:CostOfSales",
    "cash and cash equivalents": "ifrs-full:CashAndCashEquivalents",
    "short-term investments": "ifrs-full:CurrentFinancialAssets",
    "accounts receivable": "ifrs-full:TradeAndOtherCurrentReceivables",
    "inventory": "ifrs-full:Inventories",
    "inventories": "ifrs-full:Inventories",
    "prepaid expenses": "ifrs-full:OtherCurrentNonfinancialAssets",
    "other current assets": "ifrs-full:OtherCurrentAssets",
    "property, plant & equipment": "ifrs-full:PropertyPlantAndEquipment",
    "property, plant and equipment": "ifrs-full:PropertyPlantAndEquipment",
    "intangible assets": "ifrs-full:IntangibleAssetsOtherThanGoodwill",
    "long-term investments": "ifrs-full:NoncurrentFinancialAssets",
    "other non-current assets": "ifrs-full:OtherNoncurrentAssets",
    # === Balance Sheet — Liabilities ===
    "short-term loans": "ifrs-full:CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings",
    "accounts payable": "ifrs-full:TradeAndOtherCurrentPayables",
    "accrued expenses": "ifrs-full:AccrualsClassifiedAsCurrent",
    "tax payable": "ifrs-full:CurrentTaxLiabilitiesCurrent",
    "other current liabilities": "ifrs-full:OtherCurrentLiabilities",
    "current portion of long-term debt": "ifrs-full:CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings",
    "long-term debt": "ifrs-full:LongtermBorrowings",
    "deferred tax liabilities": "ifrs-full:DeferredTaxLiabilities",
    "provisions": "ifrs-full:Provisions",
    "other non-current liabilities": "ifrs-full:OtherNoncurrentLiabilities",
    # === Balance Sheet — Equity ===
    "share capital": "ifrs-full:IssuedCapital",
    "share premium": "ifrs-full:SharePremium",
    "retained earnings": "ifrs-full:RetainedEarnings",
    "revaluation reserves": "ifrs-full:RevaluationSurplus",
    "other reserves": "ifrs-full:OtherReserves",
    "total equity": "ifrs-full:Equity",
    # === Income Statement ===
    "revenue from sales": "ifrs-full:Revenue",
    "revenue from services": "ifrs-full:Revenue",
    "other operating revenue": "ifrs-full:OtherRevenue",
    "cost of goods sold": "ifrs-full:CostOfSales",
    "cost of services": "ifrs-full:CostOfSales",
    "other operating costs": "ifrs-full:OtherExpenseByFunction",
    "gross profit": "ifrs-full:GrossProfit",
    "selling expenses": "ifrs-full:DistributionCosts",
    "administrative expenses": "ifrs-full:AdministrativeExpense",
    "other operating expenses": "ifrs-full:OtherExpenseByFunction",
    "operating profit": "ifrs-full:ProfitLossFromOperatingActivities",
    "interest income": "ifrs-full:FinanceIncome",
    "interest expense": "ifrs-full:FinanceCosts",
    "other non-operating income": "ifrs-full:OtherIncome",
    "net profit before tax": "ifrs-full:ProfitLossBeforeTax",
    # === Cash Flow ===
    "net profit": "ifrs-full:ProfitLoss",
    "depreciation & amortization": "ifrs-full:AdjustmentsForDepreciationAndAmortisationExpense",
    "depreciation and amortization": "ifrs-full:AdjustmentsForDepreciationAndAmortisationExpense",
    "changes in working capital": "ifrs-full:IncreaseDecreaseInWorkingCapital",
    "other adjustments": "ifrs-full:OtherAdjustmentsToReconcileProfitLoss",
    "net cash from operating activities": "ifrs-full:CashFlowsFromUsedInOperatingActivities",
    "purchase of ppe": "ifrs-full:PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
    "sale of ppe": "ifrs-full:ProceedsFromSalesOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities",
    "interest received": "ifrs-full:InterestReceivedClassifiedAsInvestingActivities",
    "net cash from investing activities": "ifrs-full:CashFlowsFromUsedInInvestingActivities",
    "proceeds from loans": "ifrs-full:ProceedsFromBorrowingsClassifiedAsFinancingActivities",
    "repayment of loans": "ifrs-full:RepaymentsOfBorrowingsClassifiedAsFinancingActivities",
    "net cash from financing activities": "ifrs-full:CashFlowsFromUsedInFinancingActivities",
    "net change in cash": "ifrs-full:IncreaseDecreaseInCashAndCashEquivalents",
    "cash at end of period": "ifrs-full:CashAndCashEquivalents",
}


INSTANT_CONCEPTS = {
    "ifrs-full:AccrualsClassifiedAsCurrent",
    "ifrs-full:Assets",
    "ifrs-full:CashAndCashEquivalents",
    "ifrs-full:CurrentBorrowingsAndCurrentPortionOfNoncurrentBorrowings",
    "ifrs-full:CurrentFinancialAssets",
    "ifrs-full:CurrentTaxLiabilitiesCurrent",
    "ifrs-full:DeferredTaxLiabilities",
    "ifrs-full:Equity",
    "ifrs-full:IntangibleAssetsOtherThanGoodwill",
    "ifrs-full:Inventories",
    "ifrs-full:IssuedCapital",
    "ifrs-full:Liabilities",
    "ifrs-full:LongtermBorrowings",
    "ifrs-full:NoncurrentFinancialAssets",
    "ifrs-full:OtherCurrentAssets",
    "ifrs-full:OtherCurrentLiabilities",
    "ifrs-full:OtherCurrentNonfinancialAssets",
    "ifrs-full:OtherNoncurrentAssets",
    "ifrs-full:OtherNoncurrentLiabilities",
    "ifrs-full:OtherReserves",
    "ifrs-full:PropertyPlantAndEquipment",
    "ifrs-full:Provisions",
    "ifrs-full:RetainedEarnings",
    "ifrs-full:RevaluationSurplus",
    "ifrs-full:SharePremium",
    "ifrs-full:TradeAndOtherCurrentPayables",
    "ifrs-full:TradeAndOtherCurrentReceivables",
}


@dataclass
class AutoMapResult:
    """Rezultat auto-mapiranja."""

    mapping_result: MappingResult
    company_info: dict
    notes: list[dict]
    context_defs: list[dict]  # u formatu contexts_sheet_data
    unit_defs: list[dict]  # u formatu units_sheet_data
    entity_identifier: str
    entity_scheme: str
    fiscal_year_start: str
    fiscal_year_end: str
    currency: str


class AutoMapper:
    """Auto-mapira strukturirani Excel u iXBRL faktove."""

    FINANCIAL_SHEET_PATTERNS = {
        "balance sheet": "balance_sheet",
        "income statement": "income_statement",
        "cash flow": "cash_flow",
        "profit & loss": "income_statement",
        "p&l": "income_statement",
    }

    def __init__(self, workbook_path: str):
        self.wb = _load_workbook(workbook_path, data_only=True)
        self.workbook_path = workbook_path

    # ------------------------------------------------------------------
    # Detekcija formata
    # ------------------------------------------------------------------

    def is_structured_format(self) -> bool:
        """
        Detektuje da li workbook ima strukturirani format (ne mapping sheet).

        Dva načina detekcije:
        1. Ima Company Info + Balance Sheet/Income Statement sheetove
        2. Sheet sa finansijskim kolonama (Account Code, Account Name, Current Year...)
        """
        sheets_lower = [s.lower() for s in self.wb.sheetnames]
        has_company = any("company" in s for s in sheets_lower)
        has_balance = any("balance" in s for s in sheets_lower)
        has_income = any("income" in s or "p&l" in s or "profit" in s for s in sheets_lower)

        if has_company and (has_balance or has_income):
            return True

        # Fallback: detektuj po header kolonama (npr. CSV sa jednim sheetom)
        for sheet_name in self.wb.sheetnames:
            ws = self.wb[sheet_name]
            try:
                headers = [
                    str(c.value).lower().strip() if c.value else ""
                    for c in next(ws.iter_rows(min_row=1, max_row=1))
                ]
            except (StopIteration, IndexError):
                continue

            has_code = any("account code" in h or h == "code" for h in headers)
            has_name = any("account name" in h or h == "name" for h in headers)
            has_cy = any("current year" in h or h == "current" for h in headers)

            if has_code and has_name and has_cy:
                return True

        return False

    # ------------------------------------------------------------------
    # Čitanje sheetova
    # ------------------------------------------------------------------

    def read_company_info(self) -> dict:
        """Čita Company Info sheet → dict."""
        info = {}
        sheet_name = None
        for s in self.wb.sheetnames:
            if "company" in s.lower():
                sheet_name = s
                break
        if not sheet_name:
            return info

        ws = self.wb[sheet_name]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if len(row) >= 2 and row[0] is not None:
                key = str(row[0]).strip()
                val = str(row[1]).strip() if row[1] is not None else ""
                info[key] = val
        return info

    def read_taxonomy_mapping(self) -> dict[str, str]:
        """Čita Taxonomy Mapping sheet → {account_code: concept}."""
        mapping = {}
        sheet_name = None
        for s in self.wb.sheetnames:
            if "taxonomy" in s.lower() and "mapping" in s.lower():
                sheet_name = s
                break
        if not sheet_name:
            return mapping

        ws = self.wb[sheet_name]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if len(row) >= 2 and row[0] is not None and row[1] is not None:
                code = str(row[0]).strip()
                concept = str(row[1]).strip()
                if code and concept:
                    # Normalizuj prefix: ifrs: → ifrs-full:
                    if concept.startswith("ifrs:"):
                        concept = "ifrs-full:" + concept[5:]
                    elif ":" not in concept:
                        concept = "ifrs-full:" + concept
                    mapping[code] = concept
        return mapping

    def read_notes(self) -> list[dict]:
        """Čita Notes sheet → lista napomena."""
        notes = []
        sheet_name = None
        for s in self.wb.sheetnames:
            if "note" in s.lower():
                sheet_name = s
                break
        if not sheet_name:
            return notes

        ws = self.wb[sheet_name]
        for row in ws.iter_rows(min_row=2, values_only=True):
            if len(row) >= 3 and row[0] is not None:
                notes.append(
                    {
                        "id": str(row[0]).strip(),
                        "title": str(row[1]).strip() if row[1] else "",
                        "text": str(row[2]).strip() if row[2] else "",
                    }
                )
        return notes

    def _find_financial_sheets(self) -> list[tuple[str, str]]:
        """
        Pronalazi finansijske sheetove → [(sheet_name, section_key)].

        Prvo traži po imenu sheet-a (balance/income/cash flow).
        Ako ne nađe po imenu, proverava header kolone — ako sheet ima
        finansijske kolone (Account Code + Current Year), tretira ga kao
        balance_sheet (safe default).
        """
        result = []
        for sheet_name in self.wb.sheetnames:
            lower = sheet_name.lower()
            found = False
            for pattern, section in self.FINANCIAL_SHEET_PATTERNS.items():
                if pattern in lower:
                    result.append((sheet_name, section))
                    found = True
                    break

            # Fallback: ako sheet nije prepoznat po imenu, proveri header
            if not found:
                ws = self.wb[sheet_name]
                try:
                    headers = [
                        str(c.value).lower().strip() if c.value else ""
                        for c in next(ws.iter_rows(min_row=1, max_row=1))
                    ]
                except (StopIteration, IndexError):
                    continue

                has_code = any("account code" in h or h == "code" for h in headers)
                has_cy = any("current year" in h or h == "current" for h in headers)

                if has_code and has_cy:
                    # Prepoznaj tip po imenu sheet-a ili defaultuj na balance_sheet
                    if "income" in lower or "profit" in lower:
                        result.append((sheet_name, "income_statement"))
                    elif "cash" in lower:
                        result.append((sheet_name, "cash_flow"))
                    else:
                        result.append((sheet_name, "balance_sheet"))

        return result

    # ------------------------------------------------------------------
    # Glavna metoda
    # ------------------------------------------------------------------

    def auto_map(self, fiscal_year="2025", default_currency="EUR") -> AutoMapResult:
        """Glavna metoda — generiše sve iz strukturiranog Excel-a."""
        result = MappingResult()
        company_info = self.read_company_info()
        taxonomy_mapping = self.read_taxonomy_mapping()
        notes = self.read_notes()

        # Entity info — fallback na defaults ako nema Company Info sheet
        entity_identifier = (
            company_info.get("LEI", "")
            or company_info.get("Company Registration Number", "")
            or company_info.get("VAT Number", "")
            or "LEI_PLACEHOLDER"
        )
        currency = company_info.get("Currency", default_currency).strip().upper()

        # Fiscal year datumi
        fy_start = company_info.get("Fiscal Year Start", f"{fiscal_year}-01-01").split(" ")[0]
        fy_end = company_info.get("Fiscal Year End", f"{fiscal_year}-12-31").split(" ")[0]

        from dateutil.relativedelta import relativedelta

        py_start = (datetime.fromisoformat(fy_start).date() - relativedelta(years=1)).isoformat()
        py_end = (datetime.fromisoformat(fy_end).date() - relativedelta(years=1)).isoformat()

        # Konteksti (u formatu contexts_sheet_data za ContextBuilder)
        unit_id = f"U-{currency}"
        context_defs = [
            {
                "context_id": "BS-CY",
                "entity_identifier": entity_identifier,
                "entity_scheme": "",
                "period_type": "instant",
                "start_date": "",
                "end_date/instant": fy_end,
                "segment": "",
            },
            {
                "context_id": "BS-PY",
                "entity_identifier": entity_identifier,
                "entity_scheme": "",
                "period_type": "instant",
                "start_date": "",
                "end_date/instant": py_end,
                "segment": "",
            },
            {
                "context_id": "FY-CY",
                "entity_identifier": entity_identifier,
                "entity_scheme": "",
                "period_type": "duration",
                "start_date": fy_start,
                "end_date/instant": fy_end,
                "segment": "",
            },
            {
                "context_id": "FY-PY",
                "entity_identifier": entity_identifier,
                "entity_scheme": "",
                "period_type": "duration",
                "start_date": py_start,
                "end_date/instant": py_end,
                "segment": "",
            },
        ]

        # Jedinice (u formatu units_sheet_data za ContextBuilder)
        unit_defs = [
            {
                "unit_id": unit_id,
                "measure": f"iso4217:{currency}",
                "numerator": "",
                "denominator": "",
            },
        ]

        # Format za brojeve (evropski za EUR/RSD, američki za USD itd.)
        num_format = (
            "ixt:num-comma-decimal" if currency in ("EUR", "RSD", "GBP") else "ixt:num-dot-decimal"
        )

        # Prođi kroz finansijske sheetove
        financial_sheets = self._find_financial_sheets()

        for sheet_name, section in financial_sheets:
            ws = self.wb[sheet_name]

            # Pronađi kolone iz header reda
            headers = [
                str(c.value).lower().strip() if c.value else ""
                for c in next(ws.iter_rows(min_row=1, max_row=1))
            ]

            col_code = col_name = col_cy = col_py = None
            for i, h in enumerate(headers):
                if "account code" in h or h == "code":
                    col_code = i
                elif "account name" in h or h == "name" or h == "description":
                    col_name = i
                elif "current year" in h or h == "current" or h == "cy":
                    col_cy = i
                elif "previous year" in h or h == "previous" or h == "py":
                    col_py = i

            if col_code is None and col_name is None:
                continue
            if col_cy is None:
                continue

            for row in ws.iter_rows(min_row=2, values_only=True):
                if all(v is None or v == "" for v in row):
                    continue

                code = (
                    str(row[col_code]).strip()
                    if col_code is not None and col_code < len(row) and row[col_code]
                    else ""
                )
                name = (
                    str(row[col_name]).strip()
                    if col_name is not None and col_name < len(row) and row[col_name]
                    else ""
                )

                # Preskoči TOTAL redove (balance check)
                if code.upper() == "TOTAL":
                    continue
                if name.upper().startswith("TOTAL") and "=" in name:
                    continue

                # Pronađi koncept: prvo Taxonomy Mapping, pa built-in po imenu
                concept = taxonomy_mapping.get(code)
                if not concept and name:
                    concept = BUILTIN_CONCEPTS.get(name.lower())
                if not concept:
                    result.warnings.append(f"Nema mapiranja za: {code} ({name}) — preskočeno")
                    continue

                # Infer period from a known concept when a CSV has no sheet name.
                is_instant = concept in INSTANT_CONCEPTS or (
                    section == "balance_sheet" and concept not in BUILTIN_CONCEPTS.values()
                )
                period = "BS" if is_instant else "FY"
                for column, suffix in ((col_cy, "CY"), (col_py, "PY")):
                    if column is None or column >= len(row) or row[column] in (None, ""):
                        if suffix == "CY":
                            result.errors.append(f"{sheet_name} — nedostaje iznos za {name}.")
                        continue
                    try:
                        value = amount(row[column])
                    except ValueError as exc:
                        result.errors.append(f"{sheet_name} — {name} — {exc}")
                        continue
                    self._add_entry(
                        result,
                        section,
                        sheet_name,
                        code,
                        name,
                        concept,
                        f"{period}-{suffix}",
                        unit_id,
                        value,
                        num_format,
                    )

        return AutoMapResult(
            mapping_result=self._deduplicate(result),
            company_info=company_info,
            notes=notes,
            context_defs=context_defs,
            unit_defs=unit_defs,
            entity_identifier=entity_identifier,
            entity_scheme="",
            fiscal_year_start=fy_start,
            fiscal_year_end=fy_end,
            currency=currency,
        )

    def _deduplicate(self, result: MappingResult) -> MappingResult:
        """
        Agregira faktove sa istim (concept, context, unit) — sabira vrednosti.
        Resava problem kada više računa (npr. Revenue from Sales + Revenue from
        Services) mapira na isti iXBRL koncept u istom kontekstu.
        """
        groups: dict[tuple, list[MappingEntry]] = {}
        for entry in result.entries:
            key = (entry.concept, entry.context, entry.unit)
            groups.setdefault(key, []).append(entry)

        deduped = MappingResult(
            contexts_needed=result.contexts_needed,
            units_needed=result.units_needed,
            warnings=result.warnings,
            errors=result.errors,
        )

        for key, entries in groups.items():
            if len(entries) == 1:
                deduped.entries.append(entries[0])
            else:
                # Agregiraj: saberi vrednosti
                if len({e.sheet for e in entries}) != 1:
                    deduped.errors.append(
                        f"{key[0]} — duplikat u više listova. Proverite mapiranje."
                    )
                    continue
                total = sum(e.raw_value for e in entries)
                deduped.warnings.append(f"{key[0]} ({key[1]}) — sabrano {len(entries)} stavki.")
                base = entries[0]
                sign = "-" if total < 0 else ""
                agg = MappingEntry(
                    sheet=base.sheet,
                    cell=base.cell,
                    concept=base.concept,
                    context=base.context,
                    unit=base.unit,
                    decimals=max(0, -total.as_tuple().exponent),
                    scale=base.scale,
                    sign=sign,
                    format=base.format,
                    raw_value=total,
                    section=base.section,
                    label=f"{base.label} (+{len(entries) - 1} more)",
                )
                agg.display_value = display_amount(total, agg.format)
                deduped.entries.append(agg)

        return deduped

    # ------------------------------------------------------------------
    # Pomoćne metode
    # ------------------------------------------------------------------

    def _add_entry(
        self,
        result: MappingResult,
        section: str,
        sheet_name: str,
        code: str,
        name: str,
        concept: str,
        context_id: str,
        unit_id: str,
        value: Decimal,
        num_format: str,
    ) -> None:
        """Dodaje jedan MappingEntry u rezultat."""
        sign = "-" if value < 0 else ""

        entry = MappingEntry(
            sheet=sheet_name,
            cell=code,
            concept=concept,
            context=context_id,
            unit=unit_id,
            decimals=max(0, -value.as_tuple().exponent),
            scale=0,
            sign=sign,
            format=num_format,
            raw_value=value,
            section=section,
            label=name or concept,
        )
        entry.display_value = display_amount(value, num_format)
        result.entries.append(entry)
        result.contexts_needed.add(context_id)
        result.units_needed.add(unit_id)
