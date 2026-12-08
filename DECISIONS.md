# Decisiones: seguridad, errores y costos

La decisión de arquitectura está en
[docs/adr/0001-arquitectura-hexagonal.md](docs/adr/0001-arquitectura-hexagonal.md).
Este documento cubre lo que pide el enunciado: seguridad, errores y costos, y cierra con
los límites conocidos.

## Seguridad

**Sin credenciales.** El modo por defecto es determinista y no necesita ninguna. El
repositorio no contiene claves, archivos `.env` ni variables secretas. La única variable
de entorno es `EXTRACTOR`, que no es sensible.

**Sin envío.** Los borradores de consulta solo se escriben en `output/borradores/`. No hay
destinatarios ni direcciones, y no existe código capaz de enviar correos o mensajes. Lo
vigila una prueba (`tests/test_architecture.py`) que falla si algún módulo importa
bibliotecas de red, correo o ejecución de procesos (`smtplib`, `socket`, `urllib`, `http`,
`requests`, `subprocess`, entre otras). Es una lista de imports prohibidos: detecta el
descuido, no demuestra formalmente la ausencia de envío.

**Sin red.** El extractor con LLM está detrás de una interfaz (`LLMClient`) y el único
cliente incluido lee respuestas simuladas del disco. Conectar un modelo real exigiría
escribir un adaptador nuevo y agregar su dependencia; esa prueba de arquitectura obligaría
a hacerlo de forma deliberada.

**La salida de un extractor no es de confianza.** Cada dato debe citar archivo, línea y
fragmento literal. El núcleo comprueba que el fragmento exista en esa línea antes de
aceptar el dato (`validate_evidence`), y lo hace para cualquier extractor, no solo para
el LLM. Si la cita no existe, el dato queda como "evidencia inválida", no entra a la
comparación y pasa a revisión humana. La forma de la respuesta del LLM (JSON, estados,
tipos) se valida antes, en su adaptador.

**El documento es dato, no instrucción.** Una cotización podría contener texto que intente
dar órdenes a un modelo. Las defensas son estructurales: el extractor no tiene
herramientas ni acciones, su salida solo se interpreta como datos y pasa por la validación
anterior. El prompt lo advierte, pero no se depende de eso.

**Datos ficticios.** Las cotizaciones y la tasa de cambio son inventadas y están marcadas
así en los archivos, en el reporte y en los borradores.

**Decisión humana.** El sistema no elige proveedor, no ordena las ofertas y no envía las
consultas.

## Errores

Principio: el sistema degrada de forma visible y nunca en silencio. Ante la duda no
adivina: marca el dato y pregunta.

| Situación | Qué hace el sistema |
|---|---|
| Archivo ilegible, vacío o que no es UTF-8 | Va a "Documentos no procesados" en el reporte y al log. Las demás ofertas se comparan. Código de salida `1`. |
| Respuesta del LLM mal formada | Igual que el anterior, para ese documento. |
| Cita que no existe en el documento | El dato se rechaza ("evidencia inválida"), se muestra como faltante y pide revisión humana. |
| Campo ambiguo (dos valores distintos, o mencionado sin valor interpretable) | El campo queda "ambiguo" con todas las citas. No se elige ninguna. Se genera una pregunta al proveedor. |
| Número en formato no soportado (por ejemplo `1.5 kW`) | No se interpreta a medias: el campo queda "ambiguo". |
| Dato ausente | Queda "no mencionado". Nunca recibe un valor por defecto. |
| Dato declarado como no indicado | Estado propio, distinto del ausente, con su cita. |
| Moneda sin tasa configurada | No se convierte ni se adivina una tasa. Se muestra el precio original y "No comparable". |
| Potencia en otra unidad o régimen | "No verificable". No se convierte. |
| Carpeta de entrada inexistente o vacía, tasa inválida, `EXTRACTOR` desconocido | Error de configuración: aborta antes de escribir nada, con mensaje y código de salida `2`. |
| Error de programación inesperado | No se captura: la corrida termina con traza. Solo se aíslan los fallos previstos. |

El log de decisiones se escribe línea a línea mientras corre, así que conserva lo decidido
hasta el punto de una interrupción.

## Costos

**Modo determinista (por defecto): cero.** No hay llamadas externas. Las cuatro
cotizaciones se procesan en milisegundos en un portátil.

**Modo LLM: estimación.** Este repositorio no llama a ningún modelo, así que estas cifras
son un cálculo y no una medición.

Fórmula por documento:

```
costo = tokens_entrada × precio_entrada + tokens_salida × precio_salida
```

Supuestos de tamaño para una cotización breve como las de este caso: unos 500 tokens de
entrada (instrucciones más documento) y unos 600 de salida (el JSON de siete campos más un
margen para tokens de razonamiento, que también se facturan). Antes de presupuestar habría
que medirlos con el contador de tokens del proveedor.

Precios de lista de la API de Anthropic, por millón de tokens, según su tabla de precios
con corte al 3 de noviembre de 2026 (verificar antes de usar):

| Modelo | Entrada | Salida | Costo por documento | 1.000 documentos |
|---|---|---|---|---|
| `claude-opus-5-5` | USD 4,00 | USD 20,00 | USD 0,014 | USD 14 |
| `claude-haiku-5-5` | USD 0,10 | USD 0,50 | USD 0,00035 | USD 0,35 |

Para este caso de cuatro documentos, el costo estaría entre USD 0,0014 y USD 0,056 por
corrida.

Palancas si el volumen creciera: procesar por lotes cuando no hay urgencia (la API por
lotes cuesta la mitad), usar el modelo pequeño para extracción simple y dejar el grande
para documentos difíciles, y mantener el extractor por reglas como primera pasada para
llamar al LLM solo cuando un campo quede ambiguo.

El costo que más pesa no es el de tokens: un dato mal extraído en una compra de este
tamaño es mucho más caro. Por eso el diseño gasta en validación y trazabilidad.

## Otras decisiones

| Decisión | Motivo | Alternativa descartada |
|---|---|---|
| Lo faltante es un estado explícito, no `None` | `None` no distingue "no mencionado" de "declarado como no indicado" | Valores opcionales con banderas paralelas |
| El veredicto de potencia tiene tres valores | Un booleano obligaría a que B cumpla o incumpla | `cumple: bool` |
| No existe función de conversión kVA a kW | Sin factor de potencia, convertir es inventar un dato | Asumir un factor "típico" |
| Solo se excluye el duplicado exacto (hash) | Excluir por igualdad de campos podría eliminar en silencio una oferta legítima | Excluir por cualquiera de las dos señales |
| El log lleva número de secuencia y no hora | Salidas reproducibles; `output/` se puede versionar y comparar | Marca de tiempo por decisión |
| Dinero con `Decimal` | `170000 × 1,10` debe dar 187.000 exacto | `float` |
| Solo biblioteca estándar | El evaluador ejecuta sin instalar nada | pydantic para validación |

## Límites conocidos

- **El extractor por reglas está hecho a la medida** de cotizaciones breves en español con
  el formato numérico del enunciado. Un PDF, una tabla o una redacción muy distinta
  requerirían otro adaptador. El monto se espera después del código de moneda
  (`USD 185.000`); el orden inverso no se reconoce y el precio quedaría como faltante.
- **La validación de evidencia comprueba que la cita exista, no que el valor se deduzca de
  ella.** Un extractor podría citar un fragmento real y reportar un valor distinto. El
  reporte muestra cada valor junto a su fragmento para que un humano lo vea; una mejora
  sería recalcular el valor a partir del fragmento con las reglas deterministas.
- **Una omisión no se detecta.** Si un extractor dice "no mencionado" sobre un dato que sí
  está, la validación no lo nota. Comparar la salida del LLM con la del extractor por
  reglas cubriría ese caso.
- **El adaptador para un modelo real no existe** y el camino LLM nunca se ejecutó contra un
  modelo. Lo probado es la interfaz, el análisis de la respuesta y la validación.
- **El identificador de oferta depende del nombre del archivo.** Dos archivos con el mismo
  sufijo chocarían.
