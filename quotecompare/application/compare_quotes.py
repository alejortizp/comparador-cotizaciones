"""Caso de uso: comparar cotizaciones frente a un requisito.

Orquesta las reglas del dominio y habla con el exterior solo a través de puertos.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Mapping

from quotecompare.application.ports import (
    DecisionLog,
    DocumentSource,
    DraftWriter,
    ExtractionError,
    FieldExtractor,
    ReportWriter,
)
from quotecompare.domain.model import (
    FIELD_LABELS,
    Comparison,
    Decision,
    DuplicateKind,
    Field,
    FieldStatus,
    Inquiry,
    OfferResult,
    PriceComparison,
    PriceStatus,
    ProcessingFailure,
    Quote,
    Requirement,
    display_value,
    format_number,
    status_label,
)
from quotecompare.domain.rules import (
    build_questions,
    build_quote,
    convert_price,
    evaluate_power,
    find_duplicates,
    find_missing,
)

_EXTRACTION_REASONS = {
    FieldStatus.FOUND: "Fragmento literal verificado en la línea citada del documento.",
    FieldStatus.NOT_MENTIONED: (
        "Ningún fragmento del documento expresa este dato; no se asigna valor por defecto."
    ),
    FieldStatus.DECLARED_NOT_STATED: (
        "El documento declara explícitamente que el dato no está indicado; "
        "se distingue de un dato ausente."
    ),
    FieldStatus.AMBIGUOUS: (
        "Hay menciones contradictorias o no interpretables; no se elige ninguna."
    ),
}


class CompareQuotes:
    def __init__(
        self,
        *,
        source: DocumentSource,
        extractor: FieldExtractor,
        decision_log: DecisionLog,
        report_writer: ReportWriter,
        draft_writer: DraftWriter,
        requirement: Requirement,
        base_currency: str,
        fx_rates: Mapping[str, Decimal],
    ) -> None:
        self._source = source
        self._extractor = extractor
        self._log = decision_log
        self._report_writer = report_writer
        self._draft_writer = draft_writer
        self._requirement = requirement
        self._base_currency = base_currency
        self._fx_rates = dict(fx_rates)

    def run(self) -> Comparison:
        quotes, failures = self._extract_all()

        findings = find_duplicates(quotes)
        self._log_duplicates(findings, quotes)
        excluded_ids = {f.offer_id for f in findings if f.kind is DuplicateKind.EXACT}
        possible = {
            f.offer_id: f.duplicate_of for f in findings if f.kind is DuplicateKind.POSSIBLE
        }

        offers: list[OfferResult] = []
        inquiries: list[Inquiry] = []
        for quote in quotes:
            if quote.offer_id in excluded_ids:
                continue
            power = evaluate_power(quote, self._requirement)
            self._log.record(Decision(
                "potencia", quote.offer_id,
                f"Frente al requisito {self._requirement.text()}: {power.status.value}",
                power.reason,
                quote.get("power_value").evidence,
            ))
            price = convert_price(quote, self._base_currency, self._fx_rates)
            self._log.record(Decision(
                "moneda", quote.offer_id, _price_decision(price), price.note,
                quote.get("price_amount").evidence,
            ))
            questions = build_questions(quote, power, self._requirement)
            for question in questions:
                self._log.record(Decision(
                    "consulta", quote.offer_id,
                    f"Pregunta pendiente al proveedor: {question.topic}",
                    "El dato falta o no es comparable; se pregunta en vez de asumirlo.",
                ))
            offers.append(OfferResult(
                quote, power, price, find_missing(quote), possible.get(quote.offer_id)
            ))
            if questions:
                inquiries.append(Inquiry(quote.offer_id, quote.source_file, questions))

        comparison = Comparison(
            requirement=self._requirement,
            base_currency=self._base_currency,
            fx_rates=self._fx_rates,
            extractor_label=self._extractor.label,
            offers=tuple(offers),
            excluded=tuple(q for q in quotes if q.offer_id in excluded_ids),
            duplicates=tuple(findings),
            failures=tuple(failures),
            inquiries=tuple(inquiries),
        )

        self._log.record(Decision(
            "reporte", "todas",
            "El reporte presenta la comparación sin ordenar ni recomendar proveedor",
            "La selección de proveedor es una decisión humana.",
        ))
        self._report_writer.write(comparison)
        for inquiry in inquiries:
            self._draft_writer.write(inquiry, self._requirement)
            self._log.record(Decision(
                "consulta", inquiry.offer_id,
                "Borrador de consulta escrito en disco, no enviado",
                "El sistema no tiene ningún mecanismo de envío; un humano revisa y decide.",
            ))
        return comparison

    def _extract_all(self) -> tuple[list[Quote], list[ProcessingFailure]]:
        quotes: list[Quote] = []
        failures: list[ProcessingFailure] = []
        for item in self._source.load():
            if isinstance(item, ProcessingFailure):
                failures.append(item)
                self._log_failure(item)
                continue
            try:
                extracted = self._extractor.extract(item)
            except ExtractionError as exc:
                failure = ProcessingFailure(item.name, "extracción", str(exc))
                failures.append(failure)
                self._log_failure(failure)
                continue
            quote = build_quote(item, extracted)
            for field in quote.fields.values():
                self._log.record(_extraction_decision(quote, field))
            quotes.append(quote)
        # El orden por nombre de archivo decide qué duplicado sobrevive.
        quotes.sort(key=lambda q: _sort_key(q.source_file))
        return quotes, failures

    def _log_failure(self, failure: ProcessingFailure) -> None:
        self._log.record(Decision(
            failure.stage, failure.name,
            "Documento no procesado; la corrida continúa con los demás",
            failure.error,
        ))

    def _log_duplicates(self, findings, quotes: list[Quote]) -> None:
        by_id = {q.offer_id: q for q in quotes}
        for finding in findings:
            if finding.kind is DuplicateKind.EXACT:
                signals = f"mismo hash SHA-256 ({by_id[finding.offer_id].content_hash[:12]}…)"
                signals += " y mismos campos" if finding.same_fields else ""
                self._log.record(Decision(
                    "duplicados", finding.offer_id,
                    f"Excluida de la comparación: duplicado exacto de {finding.duplicate_of}",
                    f"Coincide con {finding.duplicate_of} en {signals}. "
                    "Se conserva la primera por nombre de archivo.",
                ))
            else:
                self._log.record(Decision(
                    "duplicados", finding.offer_id,
                    f"Se mantiene en la comparación, marcada como posible duplicado de "
                    f"{finding.duplicate_of}",
                    "Los campos coinciden pero el contenido no. Igualdad de campos es una "
                    "heurística: no se excluye una oferta sin revisión humana.",
                ))


def _sort_key(file_name: str) -> str:
    return file_name.rsplit(".", 1)[0]


def _extraction_decision(quote: Quote, field: Field) -> Decision:
    label = FIELD_LABELS[field.name]
    if field.status is FieldStatus.FOUND:
        decision = f"{label} = {display_value(field)}"
    elif field.status is FieldStatus.INVALID_EVIDENCE:
        decision = f"{label}: dato rechazado ({status_label(field)})"
    else:
        decision = f"{label}: faltante ({status_label(field)})"
    reason = field.note or _EXTRACTION_REASONS[field.status]
    return Decision("extracción", quote.offer_id, decision, reason, field.evidence)


def _price_decision(price: PriceComparison) -> str:
    if price.status is PriceStatus.NOT_COMPARABLE:
        return f"Precio no comparable en {price.base_currency}"
    original = f"{price.original_currency} {format_number(price.original_amount)}"
    if price.status is PriceStatus.BASE:
        return f"Precio {original}, sin conversión"
    return (
        f"Precio {original} convertido a {price.base_currency} "
        f"{format_number(price.base_amount)}"
    )
