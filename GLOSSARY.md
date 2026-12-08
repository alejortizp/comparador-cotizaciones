# Glosario

Términos del dominio tal como se usan en el código, el reporte y las pruebas.

## Potencia

**kW (kilovatio).** Unidad de potencia activa. El requisito del caso está en kW.

**kVA (kilovoltamperio).** Unidad de potencia aparente. No es intercambiable con kW: la
relación entre ambas depende del factor de potencia del equipo.

**Factor de potencia.** Relación entre potencia activa (kW) y aparente (kVA). El enunciado
no lo da, así que el sistema no convierte entre unidades: lo pregunta al proveedor.

**Régimen de potencia.** Condición de operación para la que se declara una potencia. Las
siglas COP y PRP provienen de la norma ISO 8528-1.

**COP (Continuous Operating Power).** Régimen de potencia continua. Es el régimen del
requisito. En este dominio no es el código de moneda del peso colombiano.

**PRP (Prime Rated Power).** Régimen de potencia principal. Es un régimen distinto de COP;
el enunciado no da la relación entre ambos y el sistema no asume ninguna.

## Ofertas

**Cotización.** Documento de un proveedor. Es la entrada del sistema.

**Oferta.** Una cotización ya extraída, identificada por una letra (A, B, C, A2) tomada del
nombre del archivo.

**Requisito.** Condición que debe cumplir la potencia: valor mínimo, unidad y régimen
(≥ 1.200 kW COP).

## Estados de un dato

**Encontrado.** El dato está en el documento y tiene evidencia verificada.

**No mencionado.** El documento no dice nada sobre el dato. Caso: garantía de B.

**Declarado como no indicado.** El documento menciona el dato para decir que no lo indica.
Caso: garantía de C. Se distingue del anterior porque tiene una cita.

**Ambiguo.** El documento trae valores contradictorios o una mención que no se puede
interpretar. No se elige ninguno.

**Evidencia inválida.** Un extractor reportó el dato, pero el fragmento que citó no existe
en el documento. El dato se rechaza.

**Faltante.** Cualquier dato que no esté "encontrado".

## Resultados

**Evidencia.** Archivo, número de línea y fragmento literal de donde salió un dato.

**Cumple / No cumple.** Veredictos posibles solo cuando la oferta declara la potencia en la
misma unidad y régimen del requisito.

**No verificable.** La oferta no se puede comparar con el requisito sin asumir una
equivalencia. No es "no cumple": requiere aclaración del proveedor.

**Duplicado exacto.** Dos cotizaciones con el mismo hash de contenido. La segunda se
excluye de la comparación.

**Posible duplicado.** Dos cotizaciones con los mismos campos pero distinto contenido. Se
marca y se mantiene en la tabla para revisión humana.

**Moneda de comparación.** Moneda a la que se llevan los precios (USD). El valor original
siempre se conserva y se muestra.

**No comparable.** Precio en una moneda sin tasa configurada. No se convierte.

**Decisión.** Entrada del log: qué decidió el sistema, por qué y con qué evidencia.

**Borrador de consulta.** Archivo con las preguntas pendientes para un proveedor. Nunca se
envía.
