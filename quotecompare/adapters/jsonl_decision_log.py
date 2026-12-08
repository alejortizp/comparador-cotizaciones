"""Adaptador de salida: log de decisiones en JSONL, una decisión por línea.

Cada decisión se escribe en el momento en que se toma, así el log sobrevive si
la corrida se interrumpe. Lleva número de secuencia y no hora de reloj: dos
corridas con la misma entrada producen el mismo archivo.
"""
from __future__ import annotations

import json
from pathlib import Path

from quotecompare.domain.model import Decision


class JsonlDecisionLog:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._sequence = 0
        path.write_text("", encoding="utf-8")  # cada corrida empieza un log nuevo

    def record(self, decision: Decision) -> None:
        self._sequence += 1
        entry = {
            "seq": self._sequence,
            "etapa": decision.stage,
            "sujeto": decision.subject,
            "decision": decision.decision,
            "motivo": decision.reason,
            "evidencia": [
                {"archivo": e.file, "linea": e.line, "fragmento": e.fragment}
                for e in decision.evidence
            ],
        }
        with self._path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
