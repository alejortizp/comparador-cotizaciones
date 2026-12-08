"""Adaptador de salida: borradores de consulta a proveedores.

Solo escribe archivos. No hay destinatarios, direcciones ni mecanismo de envío.
"""
from __future__ import annotations

from pathlib import Path

from quotecompare.domain.model import Inquiry, Requirement


class FsDraftWriter:
    def __init__(self, directory: Path) -> None:
        self._directory = directory
        directory.mkdir(parents=True, exist_ok=True)
        for stale in directory.glob("consulta_*.md"):  # borradores de una corrida anterior
            stale.unlink()

    def write(self, inquiry: Inquiry, requirement: Requirement) -> None:
        path = self._directory / f"consulta_{inquiry.offer_id}.md"
        path.write_text(render_draft(inquiry, requirement), encoding="utf-8")


def render_draft(inquiry: Inquiry, requirement: Requirement) -> str:
    lines = [
        "> **BORRADOR - NO ENVIADO.** Generado automáticamente a partir de datos ficticios.",
        "> Requiere revisión humana. Este sistema no envía mensajes.",
        "",
        f"**Para:** proveedor de la oferta {inquiry.offer_id}",
        f"**Asunto:** Consulta sobre su cotización ({inquiry.source_file})",
        "",
        "Estimados señores:",
        "",
        f"Para evaluar su cotización frente a nuestro requisito (potencia {requirement.text()}), "
        "necesitamos aclarar lo siguiente:",
        "",
    ]
    lines += [f"{n}. {q.text}" for n, q in enumerate(inquiry.questions, start=1)]
    lines += ["", "Quedamos atentos a su respuesta.", ""]
    return "\n".join(lines)
