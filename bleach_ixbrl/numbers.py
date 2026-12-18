"""Parse reported amounts without rounding them to display precision."""

import re
from decimal import Decimal, InvalidOperation


def amount(value) -> Decimal:
    text = str(value).strip().replace("\u00a0", "").replace(" ", "")
    if text.startswith("(") and text.endswith(")"):
        text = "-" + text[1:-1]
    if "," in text and "." in text:
        decimal = "," if text.rfind(",") > text.rfind(".") else "."
        group = "." if decimal == "," else ","
        if not re.fullmatch(
            rf"[+-]?\d{{1,3}}(?:{re.escape(group)}\d{{3}})+{re.escape(decimal)}\d+",
            text,
        ):
            raise ValueError(f"Neispravan zapis broja {value}")
        text = text.replace(group, "")
    try:
        result = Decimal(text.replace(",", "."))
    except InvalidOperation as exc:
        raise ValueError(f"Neispravan iznos {value}") from exc
    if (
        not result.is_finite()
        or abs(result.as_tuple().exponent) > 100
        or len(result.as_tuple().digits) > 100
    ):
        raise ValueError(f"Nepodržan iznos {value}")
    return result


def display_amount(value: Decimal, transformation: str) -> str:
    if not transformation:
        return format(value.copy_abs(), "f")
    text = format(value.copy_abs(), ",f")
    if transformation == "ixt:num-comma-decimal":
        return text.translate(str.maketrans(".,", ",."))
    if transformation == "ixt:num-dot-decimal":
        return text
    raise ValueError(f"Nepoznat format broja {transformation}")
