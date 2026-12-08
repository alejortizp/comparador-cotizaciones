"""Adaptador de entrada: lee cotizaciones de texto desde una carpeta."""
from __future__ import annotations

from pathlib import Path
from typing import Iterator

from quotecompare.application.ports import ConfigurationError
from quotecompare.domain.model import Document, ProcessingFailure


class FsDocumentSource:
    def __init__(self, directory: Path, pattern: str = "*.txt") -> None:
        # Se valida al construir: un error de configuración aparece antes de
        # que la corrida escriba ninguna salida.
        if not directory.is_dir():
            raise ConfigurationError(f"La carpeta de entrada no existe: {directory}")
        self._paths = sorted(directory.glob(pattern))
        if not self._paths:
            raise ConfigurationError(
                f"No hay archivos {pattern} en la carpeta de entrada: {directory}"
            )

    def load(self) -> Iterator[Document | ProcessingFailure]:
        for path in self._paths:
            yield self._read(path)

    @staticmethod
    def _read(path: Path) -> Document | ProcessingFailure:
        try:
            raw = path.read_bytes()
            text = raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            return ProcessingFailure(
                path.name, "lectura", f"El archivo no es texto UTF-8 válido ({exc.reason})."
            )
        except OSError as exc:
            return ProcessingFailure(
                path.name, "lectura", f"No se pudo leer el archivo ({exc.strerror})."
            )
        if not text.strip():
            return ProcessingFailure(path.name, "lectura", "El archivo está vacío.")
        # La oferta se identifica por el nombre del archivo: cotizacion_A2.txt -> A2.
        offer_id = path.stem.rsplit("_", 1)[-1]
        return Document(offer_id=offer_id, name=path.name, raw=raw, text=text)
