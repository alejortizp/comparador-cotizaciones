"""Configuración de la corrida: valores por defecto, argumentos y entorno.

No hay credenciales ni secretos: nada de lo que se configura aquí es sensible.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Mapping, Sequence

from quotecompare.application.ports import ConfigurationError
from quotecompare.domain.model import Requirement

EXTRACTORS = ("rules", "llm")

# Tasa FICTICIA dada por el enunciado. No es un tipo de cambio real.
DEFAULT_EUR_USD = Decimal("1.10")


@dataclass(frozen=True)
class Config:
    input_dir: Path = Path("fixtures/quotes")
    output_dir: Path = Path("output")
    requirement: Requirement = Requirement(Decimal("1200"), "kW", "COP")
    base_currency: str = "USD"
    fx_rates: Mapping[str, Decimal] = field(default_factory=lambda: {"EUR": DEFAULT_EUR_USD})
    extractor: str = "rules"
    llm_responses_dir: Path = Path("fixtures/llm_responses")


def load_config(argv: Sequence[str] | None, environ: Mapping[str, str]) -> Config:
    parser = argparse.ArgumentParser(
        prog="python -m quotecompare",
        description="Compara cotizaciones frente a un requisito y escribe reporte, "
        "log de decisiones y borradores de consulta. No envía nada.",
    )
    parser.add_argument("--input", type=Path, default=Config.input_dir,
                        help="carpeta con las cotizaciones (*.txt)")
    parser.add_argument("--output", type=Path, default=Config.output_dir,
                        help="carpeta de salida")
    parser.add_argument("--eur-usd", default=str(DEFAULT_EUR_USD),
                        help="tasa EUR/USD (ficticia; por defecto 1,10)")
    parser.add_argument("--llm-responses", type=Path, default=Config.llm_responses_dir,
                        help="carpeta con respuestas simuladas para EXTRACTOR=llm")
    args = parser.parse_args(argv)

    extractor = environ.get("EXTRACTOR", "rules").strip().lower()
    if extractor not in EXTRACTORS:
        raise ConfigurationError(
            f"EXTRACTOR={extractor!r} no es válido. Valores: {', '.join(EXTRACTORS)}."
        )
    return Config(
        input_dir=args.input,
        output_dir=args.output,
        fx_rates={"EUR": parse_rate(args.eur_usd)},
        extractor=extractor,
        llm_responses_dir=args.llm_responses,
    )


def parse_rate(text: str) -> Decimal:
    try:
        rate = Decimal(text.strip().replace(",", "."))
    except InvalidOperation as exc:
        raise ConfigurationError(f"La tasa {text!r} no es un número.") from exc
    if not rate.is_finite() or rate <= 0:
        raise ConfigurationError(f"La tasa debe ser mayor que cero (recibido: {text}).")
    return rate
