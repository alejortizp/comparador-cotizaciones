"""Adaptador de salida: reporte comparativo en Markdown.

Presenta la comparación en orden de archivo. No ordena por precio ni marca
ninguna oferta como preferida: elegir proveedor es una decisión humana.
"""
from __future__ import annotations

from pathlib import Path

from quotecompare.domain.model import (
    FIELD_LABELS,
    FIELD_NAMES,
    Comparison,
    DuplicateKind,
    Field,
    FieldStatus,
    PowerStatus,
    PriceComparison,
    PriceStatus,
    Quote,
    display_value,
    format_number,
    status_label,
)
from quotecompare.domain.rules import rate_text

_VERDICT = {
    PowerStatus.MEETS: "Cumple",
    PowerStatus.DOES_NOT_MEET: "No cumple",
    PowerStatus.NOT_VERIFIABLE: "No verificable",
}


class MarkdownReportWriter:
    def __init__(self, path: Path) -> None:
        self._path = path

    def write(self, comparison: Comparison) -> None:
        self._path.write_text(render_report(comparison), encoding="utf-8")


def render_report(c: Comparison) -> str:
    out: list[str] = []
    received = len(c.offers) + len(c.excluded) + len(c.failures)
    rates = "; ".join(
        f"1 {currency} = {rate_text(rate)} {c.base_currency}"
        for currency, rate in sorted(c.fx_rates.items())
    )

    out += [
        "# Reporte comparativo de cotizaciones",
        "",
        "> Datos ficticios de una prueba técnica. Este reporte presenta la comparación;",
        "> **no ordena ni recomienda proveedor**: esa decisión es humana.",
        "",
        "## Parámetros",
        "",
        f"- Requisito: potencia {c.requirement.text()}",
        f"- Moneda de comparación: {c.base_currency}",
        f"- Tasa de cambio (ficticia, de configuración): {rates}",
        f"- Extractor: {c.extractor_label}",
        f"- Documentos recibidos: {received}; comparados: {len(c.offers)}; "
        f"duplicados excluidos: {len(c.excluded)}; no procesados: {len(c.failures)}",
        "",
        "## Tabla comparativa",
        "",
        f"| Oferta | Potencia declarada | Frente al requisito | Precio original | "
        f"Precio en {c.base_currency} | Entrega | Garantía |",
        "|---|---|---|---|---|---|---|",
    ]
    for offer in c.offers:
        q = offer.quote
        out.append(
            f"| {q.offer_id} | {_power_cell(q)} | {_VERDICT[offer.power.status]} | "
            f"{_original_price(offer.price)} | {_base_price(offer.price)} | "
            f"{_cell(q.get('delivery_days'), ' días')} | {_cell(q.get('warranty_months'), ' meses')} |"
        )
    out += ["", "Las ofertas aparecen en orden de nombre de archivo, sin ranking."]
    for offer in c.offers:
        if offer.power.status is PowerStatus.NOT_VERIFIABLE:
            out.append(
                f"El precio de {offer.quote.offer_id} se muestra, pero su potencia aún no es "
                "comparable con el requisito."
            )

    out += ["", "## Estado frente al requisito", ""]
    for offer in c.offers:
        out.append(
            f"- **{offer.quote.offer_id} - {_VERDICT[offer.power.status]}.** {offer.power.reason}"
        )

    out += ["", "## Duplicados", ""]
    if not c.duplicates:
        out.append("No se detectaron duplicados.")
    for d in c.duplicates:
        if d.kind is DuplicateKind.EXACT:
            fields = " y mismos campos extraídos" if d.same_fields else ""
            out.append(
                f"- **{d.offer_id}** es duplicado exacto de **{d.duplicate_of}** "
                f"(mismo hash SHA-256 del contenido{fields}). Excluida de la comparación."
            )
        else:
            out.append(
                f"- **{d.offer_id}** es posible duplicado de **{d.duplicate_of}** (mismos campos, "
                "contenido distinto). Se mantiene en la tabla; requiere revisión humana."
            )

    out += ["", "## Faltantes", ""]
    missing_lines = [
        f"- **{offer.quote.offer_id}** - {FIELD_LABELS[f.name]}: {status_label(f)}."
        f"{_missing_detail(f)}"
        for offer in c.offers
        for f in offer.missing
    ]
    out += missing_lines or ["No hay datos faltantes."]

    out += ["", "## Documentos no procesados", ""]
    out += [f"- **{f.name}** ({f.stage}): {f.error}" for f in c.failures] or ["Ninguno."]

    out += ["", "## Preguntas abiertas", ""]
    if not c.inquiries:
        out.append("No hay preguntas pendientes.")
    for inquiry in c.inquiries:
        out.append(
            f"**Oferta {inquiry.offer_id}** (borrador sin enviar en "
            f"`borradores/consulta_{inquiry.offer_id}.md`):"
        )
        out.append("")
        out += [f"{n}. {q.text}" for n, q in enumerate(inquiry.questions, start=1)]
        out.append("")

    out += [
        "## Trazabilidad",
        "",
        "Cada dato de la tabla con el archivo, la línea y el fragmento literal de donde salió.",
        "",
        "| Oferta | Campo | Valor | Fuente | Fragmento literal |",
        "|---|---|---|---|---|",
    ]
    for quote in [o.quote for o in c.offers] + list(c.excluded):
        out += _trace_rows(quote)
    out.append("")
    return "\n".join(out)


def _cell(field: Field, suffix: str = "") -> str:
    if field.is_found:
        return display_value(field) + suffix
    return f"Falta: {status_label(field)}"


def _power_cell(quote: Quote) -> str:
    names = ("power_value", "power_unit", "power_rating")
    if any(quote.get(n).is_found for n in names):
        gaps = [
            f"{FIELD_LABELS[n]}: {status_label(quote.get(n))}"
            for n in names
            if not quote.get(n).is_found
        ]
        return quote.power_text() + (f" ({'; '.join(gaps)})" if gaps else "")
    return f"Falta: {status_label(quote.get('power_value'))}"


def _original_price(price: PriceComparison) -> str:
    if price.original_amount is None:
        return "Falta"
    return f"{price.original_currency} {format_number(price.original_amount)}"


def _base_price(price: PriceComparison) -> str:
    if price.status is PriceStatus.NOT_COMPARABLE:
        return "No comparable"
    text = f"{price.base_currency} {format_number(price.base_amount)}"
    if price.status is PriceStatus.CONVERTED:
        text += f" (tasa ficticia {rate_text(price.rate)})"
    return text


def _missing_detail(field: Field) -> str:
    detail = ""
    if field.evidence:
        cites = "; ".join(f"`{e.file}:{e.line}` «{_escape(e.fragment)}»" for e in field.evidence)
        label = "Cita no verificada" if field.status is FieldStatus.INVALID_EVIDENCE else "Fuente"
        detail += f" {label}: {cites}."
    if field.status is FieldStatus.INVALID_EVIDENCE:
        detail += f" {field.note} Requiere revisión humana del documento."
    return detail


def _trace_rows(quote: Quote) -> list[str]:
    rows = []
    for name in FIELD_NAMES:
        field = quote.get(name)
        value = display_value(field) if field.is_found else f"({status_label(field)})"
        if field.status is FieldStatus.INVALID_EVIDENCE or not field.evidence:
            source, fragment = "-", "-"
        else:
            source = "<br>".join(f"`{e.file}:{e.line}`" for e in field.evidence)
            fragment = "<br>".join(f"«{_escape(e.fragment)}»" for e in field.evidence)
        rows.append(f"| {quote.offer_id} | {FIELD_LABELS[name]} | {value} | {source} | {fragment} |")
    return rows


def _escape(text: str) -> str:
    return text.replace("|", "\\|")

