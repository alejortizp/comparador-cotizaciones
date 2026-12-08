"""Puertos: las interfaces que el núcleo define y los adaptadores implementan.

El caso de uso depende solo de estos contratos. Qué hay detrás (disco, reglas,
un LLM, Markdown) lo decide la raíz de composición en `__main__.py`.
"""
from __future__ import annotations

from typing import Iterable, Mapping, Protocol

from quotecompare.domain.model import (
    Comparison,
    Decision,
    Document,
    Field,
    Inquiry,
    ProcessingFailure,
    Requirement,
)


class ConfigurationError(Exception):
    """La corrida no puede empezar (carpeta inexistente, tasa inválida...). Aborta."""


class ExtractionError(Exception):
    """Un documento no se pudo extraer. Se aísla: los demás continúan."""


class DocumentSource(Protocol):
    def load(self) -> Iterable[Document | ProcessingFailure]:
        """Entrega cada documento o, si no se pudo leer, el fallo correspondiente."""


class FieldExtractor(Protocol):
    label: str

    def extract(self, document: Document) -> Mapping[str, Field]:
        """Campos con su evidencia. Lanza ExtractionError si el documento no es extraíble."""


class DecisionLog(Protocol):
    def record(self, decision: Decision) -> None:
        """Registra una decisión en el momento en que se toma."""


class ReportWriter(Protocol):
    def write(self, comparison: Comparison) -> None: ...


class DraftWriter(Protocol):
    def write(self, inquiry: Inquiry, requirement: Requirement) -> None:
        """Deja un borrador de consulta. Nunca envía nada."""
