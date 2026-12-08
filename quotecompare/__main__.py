"""Raíz de composición y línea de comandos.

Es el único módulo que sabe qué adaptador concreto va en cada puerto.

Códigos de salida: 0 correcto; 1 si algún documento no se procesó; 2 si la
configuración impide empezar.
"""
from __future__ import annotations

import os
import sys
from typing import Sequence

from quotecompare.adapters.fs_document_source import FsDocumentSource
from quotecompare.adapters.fs_draft_writer import FsDraftWriter
from quotecompare.adapters.jsonl_decision_log import JsonlDecisionLog
from quotecompare.adapters.llm_extractor import LLMExtractor, ReplayLLMClient
from quotecompare.adapters.markdown_report_writer import MarkdownReportWriter
from quotecompare.adapters.rule_extractor import RuleBasedExtractor
from quotecompare.application.compare_quotes import CompareQuotes
from quotecompare.application.ports import ConfigurationError, FieldExtractor
from quotecompare.config import Config, load_config
from quotecompare.domain.model import Comparison

REPORT_FILE = "reporte.md"
LOG_FILE = "decisiones.jsonl"
DRAFTS_DIR = "borradores"


def build_extractor(config: Config) -> FieldExtractor:
    if config.extractor == "llm":
        # No hay cliente de red en este repositorio: el único cliente es el de repetición.
        if not config.llm_responses_dir.is_dir():
            raise ConfigurationError(
                f"No existe la carpeta de respuestas simuladas: {config.llm_responses_dir}"
            )
        return LLMExtractor(
            ReplayLLMClient(config.llm_responses_dir),
            label="LLM simulado (respuestas escritas a mano, sin llamadas de red)",
        )
    return RuleBasedExtractor()


def build_use_case(config: Config) -> CompareQuotes:
    # Primero lo que puede fallar por configuración; después se tocan las salidas.
    extractor = build_extractor(config)
    source = FsDocumentSource(config.input_dir)
    config.output_dir.mkdir(parents=True, exist_ok=True)
    return CompareQuotes(
        source=source,
        extractor=extractor,
        decision_log=JsonlDecisionLog(config.output_dir / LOG_FILE),
        report_writer=MarkdownReportWriter(config.output_dir / REPORT_FILE),
        draft_writer=FsDraftWriter(config.output_dir / DRAFTS_DIR),
        requirement=config.requirement,
        base_currency=config.base_currency,
        fx_rates=config.fx_rates,
    )


def main(argv: Sequence[str] | None = None) -> int:
    try:
        config = load_config(argv, os.environ)
        comparison = build_use_case(config).run()
    except ConfigurationError as exc:
        print(f"Error de configuración: {exc}", file=sys.stderr)
        return 2
    print_summary(comparison, config)
    return 1 if comparison.failures else 0


def print_summary(comparison: Comparison, config: Config) -> None:
    print(f"Extractor: {comparison.extractor_label}")
    print(f"Requisito: potencia {comparison.requirement.text()}")
    for offer in comparison.offers:
        print(f"  {offer.quote.offer_id}: {offer.power.status.value}")
    for quote in comparison.excluded:
        print(f"  {quote.offer_id}: excluida (duplicado exacto)")
    for failure in comparison.failures:
        print(f"  {failure.name}: NO PROCESADO ({failure.error})")
    print(f"Reporte:    {config.output_dir / REPORT_FILE}")
    print(f"Decisiones: {config.output_dir / LOG_FILE}")
    print(f"Borradores: {config.output_dir / DRAFTS_DIR}/ "
          f"({len(comparison.inquiries)} sin enviar)")


if __name__ == "__main__":
    sys.exit(main())
