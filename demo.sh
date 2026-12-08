#!/usr/bin/env bash
# Demo de principio a fin. No usa red ni credenciales.
# Uso: ./demo.sh            (PYTHON=python3.12 ./demo.sh para elegir intérprete)
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"

step() { printf '\n\033[1m========== %s ==========\033[0m\n\n' "$1"; }

step "1/4  Cotizaciones de entrada (datos ficticios)"
for f in fixtures/quotes/*.txt; do
  printf -- '--- %s\n' "$f"
  cat "$f"
  echo
done
cmp fixtures/quotes/cotizacion_A.txt fixtures/quotes/cotizacion_A2.txt \
  && echo "cotizacion_A2.txt es copia byte a byte de cotizacion_A.txt"

step "2/4  Pruebas automáticas"
"$PY" -m pytest -q

step "3/4  Pipeline por defecto: extractor por reglas"
"$PY" -m quotecompare --output output
printf '\n--- output/reporte.md\n\n'
cat output/reporte.md
printf '\n--- output/decisiones.jsonl (primeras 3 y decisiones clave)\n\n'
head -n 3 output/decisiones.jsonl
grep -E '"etapa": "(duplicados|potencia|moneda)"' output/decisiones.jsonl
for f in output/borradores/*.md; do
  printf '\n--- %s\n\n' "$f"
  cat "$f"
done

step "4/4  Modo LLM simulado: el núcleo rechaza una cita inventada"
SIM_DIR="$(mktemp -d)"
EXTRACTOR=llm "$PY" -m quotecompare --output "$SIM_DIR"
printf '\n--- La respuesta simulada para C cita un fragmento que no existe:\n\n'
grep -n 'Garantía: 24 meses' fixtures/llm_responses/cotizacion_C.json
printf '\n--- Lo que dice realmente el documento:\n\n'
grep -n 'Garantía' fixtures/quotes/cotizacion_C.txt
printf '\n--- Decisión registrada:\n\n'
grep 'rechazado' "$SIM_DIR/decisiones.jsonl"
printf '\n--- Sección de faltantes del reporte:\n\n'
sed -n '/^## Faltantes/,/^## Documentos/p' "$SIM_DIR/reporte.md" | sed '$d'
rm -rf "$SIM_DIR"

step "Fin de la demo"
echo "Salidas en output/: reporte.md, decisiones.jsonl, borradores/"
echo "Nada fue enviado: los borradores solo existen en disco."
