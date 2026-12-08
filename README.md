# Comparador de cotizaciones de generadores

Prueba técnica. Un pipeline en Python que lee cuatro cotizaciones ficticias de un
generador (requisito: potencia ≥ 1.200 kW COP) y produce:

- un **reporte comparativo** en Markdown,
- un **log de decisiones** en JSONL (qué se decidió, por qué y con qué evidencia),
- **borradores de consulta** a proveedores, que solo se escriben a disco.

Todos los datos son ficticios. No hay credenciales, red ni envío de mensajes.

## Qué hace con el caso

| Oferta | Resultado |
|---|---|
| A (1.200 kW COP, USD 185.000) | Cumple el requisito. |
| B (1.500 kVA PRP, USD 160.000) | **No verificable**: ni cumple ni incumple. No se convierte kVA a kW ni se trata PRP como COP. Se pregunta al proveedor. |
| C (1.250 kW COP, EUR 170.000) | Cumple. Precio mostrado como EUR 170.000 y USD 187.000 (tasa ficticia 1,10). |
| A2 (copia de A) | Duplicado exacto, excluida de la comparación. |

Faltantes: la garantía de B **no se menciona**; la de C está **declarada como no indicada**.
El reporte no ordena ni recomienda proveedor: esa decisión es humana.

## Requisitos

- Python 3.10 o superior. Para ejecutar no hace falta instalar nada: solo usa la biblioteca estándar.
- `pytest` únicamente para las pruebas.

## Ejecución

```bash
python3 -m quotecompare
```

Lee `fixtures/quotes/*.txt` y escribe en `output/`:

```
output/reporte.md
output/decisiones.jsonl
output/borradores/consulta_B.md
output/borradores/consulta_C.md
```

`output/` está versionado como muestra, así que el resultado se puede leer sin ejecutar nada.
Las salidas son deterministas: dos corridas producen archivos idénticos.

Opciones:

| Opción | Efecto |
|---|---|
| `--input CARPETA` | Carpeta con las cotizaciones (`*.txt`). |
| `--output CARPETA` | Carpeta de salida. |
| `--eur-usd 1,10` | Tasa EUR/USD. Es un parámetro; el valor por defecto es el ficticio del enunciado. |
| `EXTRACTOR=llm` (variable de entorno) | Usa el extractor LLM con un cliente **simulado** (ver abajo). |

Códigos de salida: `0` correcto, `1` si algún documento no se pudo procesar, `2` si la
configuración impide empezar.

## Pruebas

```bash
python3 -m pip install pytest
python3 -m pytest

# o, con uv, sin instalar nada en el sistema:
uv run --with pytest python -m pytest
```

Cubren, entre otros: duplicado detectado y excluido, B no verificable, conversión de C a
USD 187.000, faltantes de garantía, trazabilidad de cada dato, aislamiento de fallos,
rechazo de citas inventadas y las reglas de arquitectura.

## Demo

```bash
./demo.sh
```

Muestra las cotizaciones, corre las pruebas, ejecuta el pipeline e imprime el reporte, el
log y los borradores, y termina con el modo LLM simulado rechazando una cita inventada.

## Modo LLM simulado

El extractor por defecto es determinista (reglas). El repositorio deja la interfaz para un
extractor con LLM y la validación de su salida, pero **no incluye ningún cliente de red**.
`EXTRACTOR=llm` conecta ese extractor a un cliente que lee respuestas escritas a mano en
`fixtures/llm_responses/`. No son salida de un modelo real.

La respuesta simulada de C cita a propósito el fragmento «Garantía: 24 meses», que no
existe en el documento. El núcleo lo rechaza: el dato queda como "evidencia inválida" y no
entra a la comparación.

## Estructura

```
quotecompare/
  domain/        modelo y reglas puras (potencia, moneda, duplicados, evidencia)
  application/   puertos y caso de uso
  adapters/      disco, extractores, reporte Markdown, log JSONL, borradores
  config.py      requisito, moneda base y tasa
  __main__.py    conecta adaptadores con el núcleo
fixtures/        cotizaciones y respuestas LLM simuladas
output/          muestra de la salida
tests/           pruebas
docs/adr/        decisión de arquitectura
```

Arquitectura hexagonal (puertos y adaptadores): las reglas no dependen de la fuente de
los documentos, del extractor ni del formato de salida. El porqué está en
[docs/adr/0001-arquitectura-hexagonal.md](docs/adr/0001-arquitectura-hexagonal.md).
Las decisiones de seguridad, errores y costos están en [DECISIONS.md](DECISIONS.md) y los
términos del dominio en [GLOSSARY.md](GLOSSARY.md).

## Supuestos

1. **Documentos de entrada.** El enunciado no entrega documentos, así que las cuatro
   cotizaciones de `fixtures/quotes/` se redactaron con exactamente sus datos. Lo único
   añadido es una etiqueta de proveedor ("Proveedor A") y texto de cortesía.
   `cotizacion_A2.txt` es copia byte a byte de `cotizacion_A.txt`.
2. **Sentido de la tasa.** "EUR/USD 1,10" se lee como 1 EUR = 1,10 USD.
3. **Requisito.** "≥ 1.200 kW COP" incluye el valor exacto: A, con 1.200 kW COP, cumple.
4. **COP es un régimen de potencia**, no el código de moneda del peso colombiano. Solo se
   leería como moneda si antecede a un monto.
5. **Sin equivalencias de potencia.** No se asume factor de potencia ni relación entre
   regímenes. Una oferta en otra unidad o régimen queda "no verificable".
6. **Sin valores por defecto.** Un dato que no aparece queda como faltante. La garantía de
   B no se asume.
7. **Plazos tal como vienen.** "Días" y "meses" se registran sin interpretar si son
   hábiles o calendario.
8. **Identificador de oferta.** Sale del nombre del archivo (`cotizacion_A2.txt` es A2).
9. **Duplicados.** Solo se excluye el duplicado exacto (mismo hash). Dos ofertas con los
   mismos campos pero distinto texto se marcan como "posible duplicado" y siguen en la
   tabla. Se conserva la primera por nombre de archivo.
10. **Sin ranking.** La tabla va en orden de archivo y no señala la más barata.
11. **Formato numérico.** Punto para miles y coma decimal, como en el enunciado.

## Uso de IA

El enunciado permite usar IA. Este repositorio se construyó con un asistente de
programación (Claude Code). Las decisiones de diseño se tomaron explícitamente antes de
escribir código y están registradas en `DECISIONS.md` y en el ADR.
