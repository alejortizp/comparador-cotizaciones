"""Reglas de negocio: funciones puras, sin entrada ni salida.

Aquí NO existe ninguna conversión de kVA a kW ni equivalencia entre regímenes
(PRP, COP). No es un olvido: sin factor de potencia ni relación entre regímenes
dada por la fuente, convertir sería inventar un dato.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Mapping, Sequence

from quotecompare.domain.model import (
    FIELD_LABELS,
    FIELD_NAMES,
    Document,
    DuplicateFinding,
    DuplicateKind,
    Field,
    FieldStatus,
    PowerAssessment,
    PowerStatus,
    PriceComparison,
    PriceStatus,
    Question,
    Quote,
    Requirement,
    status_label,
)

_NEEDS_EVIDENCE = {
    FieldStatus.FOUND,
    FieldStatus.DECLARED_NOT_STATED,
    FieldStatus.AMBIGUOUS,
}

_TOPIC = {
    "price_amount": "el precio",
    "currency": "la moneda del precio",
    "delivery_days": "el plazo de entrega",
    "warranty_months": "la garantía",
}
_REQUEST = {
    "price_amount": "el precio total y su moneda",
    "currency": "la moneda del precio",
    "delivery_days": "el plazo de entrega en días",
    "warranty_months": "el plazo de garantía en meses",
}


def validate_evidence(field: Field, document: Document) -> Field:
    """Frontera de confianza: acepta un campo solo si su cita existe en la fuente.

    Se aplica a la salida de cualquier extractor, sea por reglas o por LLM.
    """
    if field.status not in _NEEDS_EVIDENCE:
        return field
    lines = document.lines
    problems = []
    if not field.evidence:
        problems.append("el extractor no citó ningún fragmento")
    for item in field.evidence:
        if item.file != document.name:
            problems.append(f"la cita apunta a otro archivo ({item.file})")
        elif not 1 <= item.line <= len(lines):
            problems.append(f"la línea {item.line} no existe en el documento")
        elif not item.fragment.strip() or item.fragment not in lines[item.line - 1]:
            problems.append(f"el fragmento «{item.fragment}» no aparece en la línea {item.line}")
    if not problems:
        return field
    claimed = "" if field.value is None else f" Valor rechazado: {field.value}."
    return Field(
        name=field.name,
        status=FieldStatus.INVALID_EVIDENCE,
        value=None,
        evidence=field.evidence,
        note=_sentence("; ".join(problems)) + claimed,
    )


def build_quote(document: Document, extracted: Mapping[str, Field]) -> Quote:
    """Arma la cotización: lo que el extractor no trajo queda NO_MENCIONADO."""
    fields = {}
    for name in FIELD_NAMES:
        field = extracted.get(name) or Field(name, FieldStatus.NOT_MENTIONED)
        fields[name] = validate_evidence(field, document)
    return Quote(document.offer_id, document.name, document.content_hash, fields)


def find_duplicates(quotes: Sequence[Quote]) -> list[DuplicateFinding]:
    """Compara cada oferta con las anteriores que siguen en pie.

    Mismo hash -> duplicado EXACTO (se excluirá). Mismos campos con contenido
    distinto -> duplicado POSIBLE (se marca, no se excluye: es una heurística).
    El orden de `quotes` define cuál sobrevive: la primera.
    """
    findings: list[DuplicateFinding] = []
    kept: list[Quote] = []
    for quote in quotes:
        match = None
        for earlier in kept:
            same_hash = quote.content_hash == earlier.content_hash
            same_fields = quote.signature() == earlier.signature() and any(
                f.is_found for f in quote.fields.values()
            )
            if same_hash:
                match = DuplicateFinding(
                    quote.offer_id, earlier.offer_id, DuplicateKind.EXACT, True, same_fields
                )
                break
            if same_fields and match is None:
                match = DuplicateFinding(
                    quote.offer_id, earlier.offer_id, DuplicateKind.POSSIBLE, False, True
                )
        if match is not None:
            findings.append(match)
        if match is None or match.kind is DuplicateKind.POSSIBLE:
            kept.append(quote)
    return findings


def evaluate_power(quote: Quote, requirement: Requirement) -> PowerAssessment:
    """Tres veredictos. Solo se compara si unidad y régimen son los del requisito."""
    value = quote.get("power_value")
    unit = quote.get("power_unit")
    rating = quote.get("power_rating")

    not_found = [f for f in (value, unit, rating) if not f.is_found]
    if not_found:
        detail = "; ".join(f"{FIELD_LABELS[f.name]}: {status_label(f)}" for f in not_found)
        return PowerAssessment(
            PowerStatus.NOT_VERIFIABLE,
            f"No se puede evaluar la potencia ({detail}). Requiere aclaración del proveedor.",
        )

    differences = []
    if unit.value != requirement.unit:
        differences.append(f"la unidad difiere ({unit.value} frente a {requirement.unit})")
    if rating.value != requirement.rating:
        differences.append(f"el régimen difiere ({rating.value} frente a {requirement.rating})")
    if differences:
        return PowerAssessment(
            PowerStatus.NOT_VERIFIABLE,
            f"Declara {quote.power_text()} y el requisito es {requirement.text()}: "
            + "; ".join(differences)
            + ". No se convierte ni se asume equivalencia: no se dispone de factor de potencia "
            "ni de relación entre regímenes. Requiere aclaración del proveedor.",
        )

    if value.value >= requirement.min_power:
        return PowerAssessment(
            PowerStatus.MEETS,
            f"Declara {quote.power_text()}, en la misma unidad y régimen del requisito "
            f"({requirement.text()}).",
        )
    return PowerAssessment(
        PowerStatus.DOES_NOT_MEET,
        f"Declara {quote.power_text()}, por debajo del requisito ({requirement.text()}) "
        "en la misma unidad y régimen.",
    )


def convert_price(
    quote: Quote, base_currency: str, fx_rates: Mapping[str, Decimal]
) -> PriceComparison:
    """Lleva el precio a la moneda base conservando siempre el valor original."""
    amount = quote.get("price_amount")
    currency = quote.get("currency")
    if not (amount.is_found and currency.is_found):
        return PriceComparison(
            PriceStatus.NOT_COMPARABLE, None, None, None, base_currency, None,
            "Precio o moneda no disponibles en el documento.",
        )
    if currency.value == base_currency:
        return PriceComparison(
            PriceStatus.BASE, amount.value, currency.value, amount.value, base_currency, None,
            "Ya está en la moneda de comparación; no se convierte.",
        )
    rate = fx_rates.get(currency.value)
    if rate is None:
        return PriceComparison(
            PriceStatus.NOT_COMPARABLE, amount.value, currency.value, None, base_currency, None,
            f"Moneda {currency.value} sin tasa configurada: no se convierte ni se adivina una tasa.",
        )
    return PriceComparison(
        PriceStatus.CONVERTED, amount.value, currency.value, amount.value * rate,
        base_currency, rate,
        f"Convertido con la tasa de configuración {currency.value}/{base_currency} "
        f"{rate_text(rate)} (ficticia).",
    )


def find_missing(quote: Quote) -> tuple[Field, ...]:
    return tuple(f for f in quote.fields.values() if not f.is_found)


def build_questions(
    quote: Quote, power: PowerAssessment, requirement: Requirement
) -> tuple[Question, ...]:
    """Preguntas al proveedor. Lo rechazado por evidencia inválida no se pregunta:
    es un problema de extracción y va a revisión humana, no al proveedor."""
    questions: list[Question] = []
    offer = quote.offer_id

    if power.status is PowerStatus.NOT_VERIFIABLE:
        questions.append(Question(
            offer, "potencia",
            f"Nuestro requisito es una potencia {requirement.text()}. Su cotización indica "
            f"{quote.power_text()}. Por favor indiquen la potencia del equipo expresada en "
            f"{requirement.unit} {requirement.rating}.",
        ))
        unit = quote.get("power_unit")
        if unit.is_found and unit.value == "kVA" and requirement.unit == "kW":
            questions.append(Question(
                offer, "factor de potencia",
                "Por favor indiquen el factor de potencia nominal del equipo.",
            ))

    for name in ("price_amount", "currency", "delivery_days", "warranty_months"):
        field = quote.get(name)
        if name == "currency" and not quote.get("price_amount").is_found:
            continue  # ya se pregunta junto con el precio
        text = _question_for_field(field)
        if text:
            questions.append(Question(offer, FIELD_LABELS[name], text))
    return tuple(questions)


def _question_for_field(field: Field) -> str | None:
    request = _REQUEST[field.name]
    quoted = ", ".join(f"«{e.fragment}»" for e in field.evidence)
    if field.status is FieldStatus.NOT_MENTIONED:
        return f"Su cotización no menciona {_TOPIC[field.name]}. Por favor indiquen {request}."
    if field.status is FieldStatus.DECLARED_NOT_STATED:
        return f"Su cotización indica {quoted}. Por favor confirmen {request}."
    if field.status is FieldStatus.AMBIGUOUS:
        return (
            f"Su cotización contiene información contradictoria o no interpretable sobre "
            f"{request}: {quoted}. Por favor confirmen el valor correcto."
        )
    return None


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:] + "."


def rate_text(rate: Decimal) -> str:
    """Tasa en formato local (1.10 -> '1,10')."""
    return str(rate).replace(".", ",")
