"""Utilidades de prueba: rutas del repositorio, fábricas y adaptadores en memoria."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

from quotecompare.domain.model import (
    FIELD_NAMES,
    Document,
    Evidence,
    Field,
    FieldStatus,
    Quote,
    Requirement,
)

REPO = Path(__file__).resolve().parent.parent
QUOTES_DIR = REPO / "fixtures" / "quotes"
LLM_RESPONSES_DIR = REPO / "fixtures" / "llm_responses"
REQUIREMENT = Requirement(Decimal("1200"), "kW", "COP")
FX_RATES = {"EUR": Decimal("1.10")}


def make_document(text: str, name: str = "cotizacion_X.txt") -> Document:
    offer_id = name.rsplit(".", 1)[0].rsplit("_", 1)[-1]
    return Document(offer_id=offer_id, name=name, raw=text.encode("utf-8"), text=text)


def make_quote(offer_id: str = "X", content_hash: str = "hash-x", **values) -> Quote:
    """Cotización con los campos dados como ENCONTRADOS y el resto NO_MENCIONADO."""
    fields = {}
    for name in FIELD_NAMES:
        if name in values:
            evidence = (Evidence(f"cotizacion_{offer_id}.txt", 1, str(values[name])),)
            fields[name] = Field(name, FieldStatus.FOUND, values[name], evidence)
        else:
            fields[name] = Field(name, FieldStatus.NOT_MENTIONED)
    return Quote(offer_id, f"cotizacion_{offer_id}.txt", content_hash, fields)


class InMemorySource:
    def __init__(self, items):
        self._items = list(items)

    def load(self):
        return iter(self._items)


class ListDecisionLog:
    def __init__(self):
        self.decisions = []

    def record(self, decision):
        self.decisions.append(decision)


class CapturingReportWriter:
    def __init__(self):
        self.comparisons = []

    def write(self, comparison):
        self.comparisons.append(comparison)


class CapturingDraftWriter:
    def __init__(self):
        self.inquiries = []

    def write(self, inquiry, requirement):
        self.inquiries.append(inquiry)
