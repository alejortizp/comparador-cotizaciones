# Reporte comparativo de cotizaciones

> Datos ficticios de una prueba técnica. Este reporte presenta la comparación;
> **no ordena ni recomienda proveedor**: esa decisión es humana.

## Parámetros

- Requisito: potencia ≥ 1.200 kW COP
- Moneda de comparación: USD
- Tasa de cambio (ficticia, de configuración): 1 EUR = 1,10 USD
- Extractor: reglas deterministas
- Documentos recibidos: 4; comparados: 3; duplicados excluidos: 1; no procesados: 0

## Tabla comparativa

| Oferta | Potencia declarada | Frente al requisito | Precio original | Precio en USD | Entrega | Garantía |
|---|---|---|---|---|---|---|
| A | 1.200 kW COP | Cumple | USD 185.000 | USD 185.000 | 21 días | 12 meses |
| B | 1.500 kVA PRP | No verificable | USD 160.000 | USD 160.000 | 14 días | Falta: no mencionada |
| C | 1.250 kW COP | Cumple | EUR 170.000 | USD 187.000 (tasa ficticia 1,10) | 35 días | Falta: declarada como no indicada |

Las ofertas aparecen en orden de nombre de archivo, sin ranking.
El precio de B se muestra, pero su potencia aún no es comparable con el requisito.

## Estado frente al requisito

- **A - Cumple.** Declara 1.200 kW COP, en la misma unidad y régimen del requisito (≥ 1.200 kW COP).
- **B - No verificable.** Declara 1.500 kVA PRP y el requisito es ≥ 1.200 kW COP: la unidad difiere (kVA frente a kW); el régimen difiere (PRP frente a COP). No se convierte ni se asume equivalencia: no se dispone de factor de potencia ni de relación entre regímenes. Requiere aclaración del proveedor.
- **C - Cumple.** Declara 1.250 kW COP, en la misma unidad y régimen del requisito (≥ 1.200 kW COP).

## Duplicados

- **A2** es duplicado exacto de **A** (mismo hash SHA-256 del contenido y mismos campos extraídos). Excluida de la comparación.

## Faltantes

- **B** - garantía: no mencionada.
- **C** - garantía: declarada como no indicada. Fuente: `cotizacion_C.txt:9` «Garantía: no indicada».

## Documentos no procesados

Ninguno.

## Preguntas abiertas

**Oferta B** (borrador sin enviar en `borradores/consulta_B.md`):

1. Nuestro requisito es una potencia ≥ 1.200 kW COP. Su cotización indica 1.500 kVA PRP. Por favor indiquen la potencia del equipo expresada en kW COP.
2. Por favor indiquen el factor de potencia nominal del equipo.
3. Su cotización no menciona la garantía. Por favor indiquen el plazo de garantía en meses.

**Oferta C** (borrador sin enviar en `borradores/consulta_C.md`):

1. Su cotización indica «Garantía: no indicada». Por favor confirmen el plazo de garantía en meses.

## Trazabilidad

Cada dato de la tabla con el archivo, la línea y el fragmento literal de donde salió.

| Oferta | Campo | Valor | Fuente | Fragmento literal |
|---|---|---|---|---|
| A | potencia | 1.200 | `cotizacion_A.txt:5` | «1.200 kW COP» |
| A | unidad de potencia | kW | `cotizacion_A.txt:5` | «1.200 kW COP» |
| A | régimen de potencia | COP | `cotizacion_A.txt:5` | «1.200 kW COP» |
| A | precio | 185.000 | `cotizacion_A.txt:6` | «USD 185.000» |
| A | moneda | USD | `cotizacion_A.txt:6` | «USD 185.000» |
| A | plazo de entrega | 21 | `cotizacion_A.txt:7` | «Entrega: 21 días» |
| A | garantía | 12 | `cotizacion_A.txt:8` | «Garantía: 12 meses» |
| B | potencia | 1.500 | `cotizacion_B.txt:5` | «1.500 kVA PRP» |
| B | unidad de potencia | kVA | `cotizacion_B.txt:5` | «1.500 kVA PRP» |
| B | régimen de potencia | PRP | `cotizacion_B.txt:5` | «1.500 kVA PRP» |
| B | precio | 160.000 | `cotizacion_B.txt:6` | «USD 160.000» |
| B | moneda | USD | `cotizacion_B.txt:6` | «USD 160.000» |
| B | plazo de entrega | 14 | `cotizacion_B.txt:6` | «entrega se realiza en 14 días» |
| B | garantía | (no mencionada) | - | - |
| C | potencia | 1.250 | `cotizacion_C.txt:4` | «1.250 kW COP» |
| C | unidad de potencia | kW | `cotizacion_C.txt:4` | «1.250 kW COP» |
| C | régimen de potencia | COP | `cotizacion_C.txt:4` | «1.250 kW COP» |
| C | precio | 170.000 | `cotizacion_C.txt:7` | «EUR 170.000» |
| C | moneda | EUR | `cotizacion_C.txt:7` | «EUR 170.000» |
| C | plazo de entrega | 35 | `cotizacion_C.txt:8` | «Entrega en 35 días» |
| C | garantía | (declarada como no indicada) | `cotizacion_C.txt:9` | «Garantía: no indicada» |
| A2 | potencia | 1.200 | `cotizacion_A2.txt:5` | «1.200 kW COP» |
| A2 | unidad de potencia | kW | `cotizacion_A2.txt:5` | «1.200 kW COP» |
| A2 | régimen de potencia | COP | `cotizacion_A2.txt:5` | «1.200 kW COP» |
| A2 | precio | 185.000 | `cotizacion_A2.txt:6` | «USD 185.000» |
| A2 | moneda | USD | `cotizacion_A2.txt:6` | «USD 185.000» |
| A2 | plazo de entrega | 21 | `cotizacion_A2.txt:7` | «Entrega: 21 días» |
| A2 | garantía | 12 | `cotizacion_A2.txt:8` | «Garantía: 12 meses» |
