"""Extractor determinista por reglas. Es el extractor por defecto: sin red ni credenciales.

Busca patrones de valor línea por línea, no etiquetas fijas, y guarda de cada
dato la línea y el fragmento literal. Está hecho a la medida de cotizaciones
breves en español; sus límites están descritos en DECISIONS.md.

Formato numérico soportado: punto para miles y coma decimal (1.200 / 1,10).
Un número que no encaja (por ejemplo "1.5 kW") NO se interpreta a medias: el
campo queda AMBIGUO.
"""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Mapping

from quotecompare.domain.model import Document, Evidence, Field, FieldStatus, FieldValue

_NUMBER = r"(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?"

# "1.200 kW COP": número, unidad y, si la hay, la sigla del régimen que le sigue.
# Nota: COP aquí es régimen de potencia. Como código de moneda solo se lee si va
# delante de un monto ("COP 185.000"), ver _PRICE.
_POWER = re.compile(
    rf"(?<![\d.,])(?P<value>{_NUMBER})\s*(?P<unit>(?i:kVA|kW))\b(?:\s+(?P<rating>[A-Z]{{3}})\b)?"
)
_POWER_MENTION = re.compile(r"(?i)\b(?:kVA|kW)\b")

# "USD 185.000": código de moneda de tres letras seguido del monto.
_PRICE = re.compile(rf"(?<![A-Za-z])(?P<currency>[A-Z]{{3}})[ \t]*(?P<amount>{_NUMBER})(?![.,]?\d)")

_DELIVERY = re.compile(r"(?i)entrega\D{0,40}?(?P<days>\d+)\s*d[ií]as\b")
_DELIVERY_MENTION = re.compile(r"(?i)\bentrega\b")

_WARRANTY = re.compile(r"(?i)garant[ií]a\D{0,40}?(?P<months>\d+)\s*mes(?:es)?\b")
_WARRANTY_NOT_STATED = re.compile(
    r"(?i)garant[ií]a[^.\n]{0,40}?\bno\s+(?:indicad[ao]|especificad[ao])\b"
)
_WARRANTY_MENTION = re.compile(r"(?i)\bgarant[ií]a\b")

_UNITS = {"kw": "kW", "kva": "kVA"}


def parse_number(text: str) -> Decimal:
    return Decimal(text.replace(".", "").replace(",", "."))


class RuleBasedExtractor:
    label = "reglas deterministas"

    def extract(self, document: Document) -> Mapping[str, Field]:
        found: dict[str, list[tuple[FieldValue, Evidence]]] = {
            name: [] for name in (
                "power_value", "power_unit", "power_rating",
                "price_amount", "currency", "delivery_days", "warranty_months",
            )
        }
        declared_absent: dict[str, list[Evidence]] = {"warranty_months": []}
        unparsed: dict[str, list[Evidence]] = {
            "power": [], "delivery_days": [], "warranty_months": []
        }

        for number, line in enumerate(document.lines, start=1):
            def cite(fragment: str) -> Evidence:
                return Evidence(document.name, number, fragment)

            power = list(_POWER.finditer(line))
            for match in power:
                evidence = cite(match.group(0))
                found["power_value"].append((parse_number(match["value"]), evidence))
                found["power_unit"].append((_UNITS[match["unit"].lower()], evidence))
                if match["rating"]:
                    found["power_rating"].append((match["rating"], evidence))
            if not power and _POWER_MENTION.search(line):
                unparsed["power"].append(cite(line.strip()))

            for match in _PRICE.finditer(line):
                evidence = cite(match.group(0))
                found["price_amount"].append((parse_number(match["amount"]), evidence))
                found["currency"].append((match["currency"], evidence))

            delivery = list(_DELIVERY.finditer(line))
            for match in delivery:
                found["delivery_days"].append((int(match["days"]), cite(match.group(0))))
            if not delivery and _DELIVERY_MENTION.search(line):
                unparsed["delivery_days"].append(cite(line.strip()))

            warranty = list(_WARRANTY.finditer(line))
            not_stated = list(_WARRANTY_NOT_STATED.finditer(line))
            for match in warranty:
                found["warranty_months"].append((int(match["months"]), cite(match.group(0))))
            for match in not_stated:
                declared_absent["warranty_months"].append(cite(match.group(0)))
            if not warranty and not not_stated and _WARRANTY_MENTION.search(line):
                unparsed["warranty_months"].append(cite(line.strip()))

        def resolve(name: str, unparsed_key: str | None = None) -> Field:
            return _resolve(
                name,
                found[name],
                declared_absent.get(name, []),
                unparsed.get(unparsed_key, []) if unparsed_key else [],
            )

        return {
            "power_value": resolve("power_value", "power"),
            "power_unit": resolve("power_unit", "power"),
            "power_rating": resolve("power_rating"),
            "price_amount": resolve("price_amount"),
            "currency": resolve("currency"),
            "delivery_days": resolve("delivery_days", "delivery_days"),
            "warranty_months": resolve("warranty_months", "warranty_months"),
        }


def _resolve(
    name: str,
    found: list[tuple[FieldValue, Evidence]],
    declared_absent: list[Evidence],
    unparsed: list[Evidence],
) -> Field:
    """Decide el estado de un campo a partir de todas sus menciones.

    Valores distintos, o un valor junto a un "no indicada", son contradicción:
    AMBIGUO con todas las evidencias. Una mención no interpretable solo cuenta
    si no hay ninguna interpretable.
    """
    values = {value for value, _ in found}
    evidence = tuple(e for _, e in found) + tuple(declared_absent)
    if len(values) > 1 or (values and declared_absent):
        return Field(name, FieldStatus.AMBIGUOUS, None, evidence,
                     "El documento contiene valores contradictorios para este dato.")
    if values:
        return Field(name, FieldStatus.FOUND, next(iter(values)), evidence)
    if declared_absent:
        return Field(name, FieldStatus.DECLARED_NOT_STATED, None, evidence)
    if unparsed:
        return Field(name, FieldStatus.AMBIGUOUS, None, tuple(unparsed),
                     "El documento menciona este dato pero no en un formato interpretable.")
    return Field(name, FieldStatus.NOT_MENTIONED)

