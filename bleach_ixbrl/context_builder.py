"""
Context Builder — generiše XBRL kontekste i jedinice za ix:header.

Kontekst definiše:
  - entity (identifikator + scheme)
  - period (duration ili instant)
  - segment (opciono — za dimensioned reporting)

Jedinica definiše:
  - measure (npr. iso4217:EUR)
  - ili ratio (numerator/denominator) za npr. EPS
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .taxonomy_config import get_taxonomy


@dataclass
class ContextDef:
    """Definicija XBRL konteksta."""

    context_id: str
    entity_identifier: str
    entity_scheme: str
    period_type: str = "duration"  # "duration" | "instant"
    start_date: str | None = None  # ISO format YYYY-MM-DD
    end_date: str | None = None  # ISO format — za duration = endDate, za instant = instantDate
    instant_date: str | None = None
    segment: list[dict] = field(default_factory=list)  # dimensional segmenti


@dataclass
class UnitDef:
    """Definicija XBRL jedinice."""

    unit_id: str
    measure: str = ""  # npr. "iso4217:EUR"
    numerator: str = ""  # za ratio tipove
    denominator: str = ""  # za ratio tipove


class ContextBuilder:
    """Gradi XBRL kontekste i jedinice za ix:header."""

    def __init__(self, taxonomy_key: str = "esef"):
        self.taxonomy = get_taxonomy(taxonomy_key)
        self.contexts: dict[str, ContextDef] = {}
        self.units: dict[str, UnitDef] = {}

    def add_context(
        self,
        context_id: str,
        entity_identifier: str,
        entity_scheme: str | None = None,
        period_type: str = "duration",
        start_date: str | None = None,
        end_date: str | None = None,
        instant_date: str | None = None,
        segment: list[dict] | None = None,
    ) -> ContextDef:
        """Dodaje kontekst u kolekciju."""
        if context_id in self.contexts:
            raise ValueError(f"Duplikat konteksta {context_id}")
        if period_type == "instant":
            instant_date = date.fromisoformat(str(instant_date).split(" ")[0]).isoformat()
        elif period_type == "duration":
            start_date = date.fromisoformat(str(start_date).split(" ")[0]).isoformat()
            end_date = date.fromisoformat(str(end_date).split(" ")[0]).isoformat()
            if start_date > end_date:
                raise ValueError(f"Obrnut period {context_id}")
        else:
            raise ValueError(f"Nepoznat tip perioda {period_type}")
        ctx = ContextDef(
            context_id=context_id,
            entity_identifier=entity_identifier,
            entity_scheme=entity_scheme or self.taxonomy["lei_scheme"],
            period_type=period_type,
            start_date=start_date,
            end_date=end_date,
            instant_date=instant_date,
            segment=segment or [],
        )
        self.contexts[context_id] = ctx
        return ctx

    def add_unit(
        self,
        unit_id: str,
        measure: str = "",
        numerator: str = "",
        denominator: str = "",
    ) -> UnitDef:
        """Dodaje jedinicu u kolekciju."""
        unit = UnitDef(
            unit_id=unit_id,
            measure=measure,
            numerator=numerator,
            denominator=denominator,
        )
        self.units[unit_id] = unit
        return unit

    def add_default_currency_unit(self, currency: str | None = None) -> UnitDef:
        """Dodaje default valutnu jedinicu (npr. U-EUR → iso4217:EUR)."""
        cur = currency or self.taxonomy["default_currency"]
        unit_id = f"U-{cur}"
        return self.add_unit(unit_id, measure=f"iso4217:{cur}")

    def build_from_mapping(
        self,
        contexts_needed: set[str],
        units_needed: set[str],
        contexts_sheet_data: list[dict] | None = None,
        units_sheet_data: list[dict] | None = None,
        entity_identifier: str = "LEI_PLACEHOLDER",
        entity_scheme: str | None = None,
        fiscal_year: str = "2025",
    ) -> None:
        """
        Gradi kontekste i jedinice na osnovu mapping potreba.

        Ako su prosleđeni podaci iz contexts/units sheeet-ova, koristi njih.
        U suprotnom, generiše automatski iz fiscal_year.
        """
        scheme = entity_scheme or self.taxonomy["lei_scheme"]

        # --- Konteksti ---
        if contexts_sheet_data:
            for row in contexts_sheet_data:
                ctx_id = str(row.get("context_id", "")).strip()
                if not ctx_id or ctx_id not in contexts_needed:
                    continue
                # Kolona u sheet-u je "end_date/instant" — kombinovana.
                # Za duration → end_date, za instant → instant_date.
                combined_date = (
                    str(
                        row.get("end_date/instant", "")
                        or row.get("end_date", "")
                        or row.get("instant_date", "")
                    ).strip()
                    or None
                )
                ptype = str(row.get("period_type", "duration")).strip()
                start = str(row.get("start_date", "")).strip() or None
                if ptype == "instant":
                    end_d = None
                    instant_d = combined_date
                else:
                    end_d = combined_date
                    instant_d = None
                if row.get("segment"):
                    raise ValueError(f"Dimenzije nisu podržane za {ctx_id}.")
                identifier = str(row.get("entity_identifier", "")).strip()
                if entity_identifier != "LEI_PLACEHOLDER" or not identifier:
                    identifier = entity_identifier
                self.add_context(
                    context_id=ctx_id,
                    entity_identifier=identifier,
                    entity_scheme=str(row.get("entity_scheme", scheme)) or scheme,
                    period_type=ptype,
                    start_date=start,
                    end_date=end_d,
                    instant_date=instant_d,
                )
        else:
            # Auto-generiši kontekste
            for ctx_id in sorted(contexts_needed):
                ctx_id_lower = ctx_id.lower()
                if "instant" in ctx_id_lower or "bs" in ctx_id_lower:
                    # Balance sheet — instant
                    self.add_context(
                        context_id=ctx_id,
                        entity_identifier=entity_identifier,
                        entity_scheme=scheme,
                        period_type="instant",
                        instant_date=f"{fiscal_year}-12-31",
                    )
                else:
                    # Default — duration (FY)
                    self.add_context(
                        context_id=ctx_id,
                        entity_identifier=entity_identifier,
                        entity_scheme=scheme,
                        period_type="duration",
                        start_date=f"{fiscal_year}-01-01",
                        end_date=f"{fiscal_year}-12-31",
                    )

        missing = contexts_needed - self.contexts.keys()
        if missing:
            raise ValueError(f"Nedostaju konteksti {sorted(missing)}")

        for unit_id in sorted(units_needed):
            if units_sheet_data:
                rows = [
                    row
                    for row in units_sheet_data
                    if str(row.get("unit_id", "")).strip() == unit_id
                ]
                if len(rows) != 1:
                    raise ValueError(f"Potrebna je jedna definicija za {unit_id}.")
                row = rows[0]
                measure, numerator, denominator = (
                    str(row.get(k, "")).strip() for k in ("measure", "numerator", "denominator")
                )
                if bool(numerator) != bool(denominator) or bool(measure) == bool(numerator):
                    raise ValueError(f"Neispravna jedinica {unit_id}")
                self.add_unit(unit_id, measure, numerator, denominator)
            elif unit_id in {"U-shares", "U-pure"}:
                self.add_unit(unit_id, measure=f"xbrli:{unit_id[2:]}")
            elif unit_id.startswith("U-") and len(unit_id) == 5:
                self.add_unit(unit_id, measure=f"iso4217:{unit_id[2:]}")
            else:
                raise ValueError(f"Nedostaje definicija jedinice {unit_id}")

    def to_template_context(self) -> dict:
        """Vraća dict konteksta za Jinja2 šablon."""
        return {
            "contexts": [
                {
                    "id": ctx.context_id,
                    "entity_identifier": ctx.entity_identifier,
                    "entity_scheme": ctx.entity_scheme,
                    "period_type": ctx.period_type,
                    "start_date": ctx.start_date,
                    "end_date": ctx.end_date,
                    "instant_date": ctx.instant_date,
                    "segment": ctx.segment,
                }
                for ctx in self.contexts.values()
            ],
            "units": [
                {
                    "id": u.unit_id,
                    "measure": u.measure,
                    "numerator": u.numerator,
                    "denominator": u.denominator,
                }
                for u in self.units.values()
            ],
        }
