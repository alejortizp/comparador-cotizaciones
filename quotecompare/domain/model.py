"""Modelo de dominio.

Regla de dependencia: este módulo solo importa biblioteca estándar. No conoce
archivos, formatos de salida ni extractores.

Idea central: lo desconocido es un estado explícito, nunca un valor por defecto.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from typing import Mapping, Union

FieldValue = Union[Decimal, int, str, None]

# Los siete campos que se extraen de cada cotización.
FIELD_NAMES = (
    "power_value",
    "power_unit",
    "power_rating",
    "price_amount",
    "currency",
    "delivery_days",
    "warranty_months",
)

FIELD_LABELS = {
    "power_value": "potencia",
    "power_unit": "unidad de potencia",
    "power_rating": "régimen de potencia",
    "price_amount": "precio",
    "currency": "moneda",
    "delivery_days": "plazo de entrega",
    "warranty_months": "garantía",
}

_FEMININE = {"power_value", "power_unit", "currency", "warranty_months"}


class FieldStatus(Enum):
    FOUND = "encontrado"
    NOT_MENTIONED = "no_mencionado"  # el documento no dice nada
    DECLARED_NOT_STATED = "declarado_no_indicado"  # el documento dice "no indicada"
    AMBIGUOUS = "ambiguo"  # menciones contradictorias o no interpretables
    INVALID_EVIDENCE = "evidencia_invalida"  # el fragmento citado no está en la fuente


class PowerStatus(Enum):
    MEETS = "cumple"
    DOES_NOT_MEET = "no_cumple"
    NOT_VERIFIABLE = "no_verificable"


class PriceStatus(Enum):
    BASE = "moneda_base"
    CONVERTED = "convertido"
    NOT_COMPARABLE = "no_comparable"


class DuplicateKind(Enum):
    EXACT = "exacto"  # mismo hash de contenido: se excluye
    POSSIBLE = "posible"  # mismos campos, contenido distinto: solo se marca


@dataclass(frozen=True)
class Evidence:
    """De dónde salió un dato: archivo, línea (desde 1) y fragmento literal."""

    file: str
    line: int
    fragment: str


@dataclass(frozen=True)
class Field:
    name: str
    status: FieldStatus
    value: FieldValue = None
    evidence: tuple[Evidence, ...] = ()
    note: str = ""

    @property
    def is_found(self) -> bool:
        return self.status is FieldStatus.FOUND


@dataclass(frozen=True)
class Document:
    offer_id: str
    name: str
    raw: bytes
    text: str

    @property
    def lines(self) -> list[str]:
        return self.text.splitlines()

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(self.raw).hexdigest()


@dataclass(frozen=True)
class ProcessingFailure:
    name: str
    stage: str
    error: str


@dataclass(frozen=True)
class Quote:
    offer_id: str
    source_file: str
    content_hash: str
    fields: Mapping[str, Field]

    def get(self, name: str) -> Field:
        return self.fields[name]

    def signature(self) -> tuple:
        """Estado y valor de cada campo, para comparar ofertas campo a campo."""
        return tuple((n, self.fields[n].status, self.fields[n].value) for n in FIELD_NAMES)

    def power_text(self) -> str:
        """Potencia tal como la declara el documento, sin interpretar."""
        parts = [
            display_value(self.fields[n])
            for n in ("power_value", "power_unit", "power_rating")
            if self.fields[n].is_found
        ]
        return " ".join(parts) if parts else "sin potencia interpretable"


@dataclass(frozen=True)
class Requirement:
    min_power: Decimal
    unit: str
    rating: str

    def text(self) -> str:
        return f"≥ {format_number(self.min_power)} {self.unit} {self.rating}"


@dataclass(frozen=True)
class PowerAssessment:
    status: PowerStatus
    reason: str


@dataclass(frozen=True)
class PriceComparison:
    status: PriceStatus
    original_amount: Decimal | None
    original_currency: str | None
    base_amount: Decimal | None
    base_currency: str
    rate: Decimal | None
    note: str


@dataclass(frozen=True)
class DuplicateFinding:
    offer_id: str
    duplicate_of: str
    kind: DuplicateKind
    same_hash: bool
    same_fields: bool


@dataclass(frozen=True)
class Question:
    offer_id: str
    topic: str
    text: str


@dataclass(frozen=True)
class Inquiry:
    """Preguntas pendientes para el proveedor de una oferta."""

    offer_id: str
    source_file: str
    questions: tuple[Question, ...]


@dataclass(frozen=True)
class Decision:
    """Qué se decidió, por qué y con qué evidencia."""

    stage: str
    subject: str
    decision: str
    reason: str
    evidence: tuple[Evidence, ...] = ()


@dataclass(frozen=True)
class OfferResult:
    quote: Quote
    power: PowerAssessment
    price: PriceComparison
    missing: tuple[Field, ...]
    possible_duplicate_of: str | None = None


@dataclass(frozen=True)
class Comparison:
    requirement: Requirement
    base_currency: str
    fx_rates: Mapping[str, Decimal]
    extractor_label: str
    offers: tuple[OfferResult, ...]
    excluded: tuple[Quote, ...]
    duplicates: tuple[DuplicateFinding, ...]
    failures: tuple[ProcessingFailure, ...]
    inquiries: tuple[Inquiry, ...]


def format_number(value: Decimal | int) -> str:
    """Formato local: punto para miles, coma decimal (185000 -> '185.000')."""
    number = Decimal(value)
    if number == number.to_integral_value():
        return f"{int(number):,}".replace(",", ".")
    whole, fraction = f"{number:,.2f}".split(".")
    return whole.replace(",", ".") + "," + fraction


def display_value(field: Field) -> str:
    if isinstance(field.value, Decimal):
        return format_number(field.value)
    return "" if field.value is None else str(field.value)


def status_label(field: Field) -> str:
    end = "a" if field.name in _FEMININE else "o"
    return {
        FieldStatus.FOUND: f"encontrad{end}",
        FieldStatus.NOT_MENTIONED: f"no mencionad{end}",
        FieldStatus.DECLARED_NOT_STATED: f"declarad{end} como no indicad{end}",
        FieldStatus.AMBIGUOUS: f"ambigu{end}",
        FieldStatus.INVALID_EVIDENCE: "evidencia inválida",
    }[field.status]
