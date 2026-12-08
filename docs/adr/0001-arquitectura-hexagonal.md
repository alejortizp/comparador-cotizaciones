# ADR 0001: Arquitectura hexagonal para el comparador de cotizaciones

## Estado

Aceptado.

## Fecha

2026-12-08

## Contexto

El sistema lee cuatro cotizaciones, extrae siete campos, aplica unas pocas reglas
(potencia, moneda, duplicados, faltantes) y escribe tres salidas. El problema es pequeño:
cabe en un solo archivo.

Hay tres fuerzas que empujan a separar más de lo que el tamaño pide:

- El enunciado exige un extractor intercambiable (reglas por defecto, LLM opcional) y que
  la salida de ese extractor se valide contra la fuente.
- Las reglas centrales ("no asumir equivalencias", "nunca un valor por defecto") deben
  poder leerse y probarse sin disco ni formatos de salida.
- Es una prueba técnica: la estructura también comunica cómo se separan negocio e
  infraestructura.

En contra: el límite es de tres horas y la entrega debe ser pequeña y fácil de explicar.

## Decisión

Arquitectura hexagonal (puertos y adaptadores), dimensionada al mínimo:

- **Dominio** (`quotecompare/domain`): modelo y reglas como funciones puras. Solo importa
  biblioteca estándar.
- **Aplicación** (`quotecompare/application`): un caso de uso, `CompareQuotes`, y cinco
  puertos de salida: `DocumentSource`, `FieldExtractor`, `DecisionLog`, `ReportWriter` y
  `DraftWriter`.
- **Adaptadores** (`quotecompare/adapters`): disco, extractor por reglas, extractor LLM con
  cliente simulado, reporte Markdown, log JSONL y borradores.
- **Raíz de composición** (`quotecompare/__main__.py`): el único módulo que conoce
  adaptadores concretos.

La validación de evidencia vive en el dominio y se aplica a la salida de cualquier
extractor. La regla de dependencia (los imports apuntan hacia adentro) se comprueba con
una prueba automática sobre los imports reales.

Motivo: mostrar que las reglas de negocio no dependen de la fuente de los documentos, del
extractor ni del formato de salida. Costo aceptado: más archivos de los que el problema
exige.

## Alternativas consideradas

### Un solo script

- **A favor:** lo más corto y directo de leer; cero estructura que explicar.
- **En contra:** las pruebas tocarían disco; el extractor LLM sería una rama `if/else`
  mezclada con las reglas; la validación de evidencia quedaría pegada a un extractor.
- **Por qué no:** el enunciado pide un extractor intercambiable y validado. Un script lo
  resuelve, pero sin una frontera clara entre lo que se confía y lo que no.

### Paquete pequeño con núcleo funcional y un único punto de extensión

Funciones puras encadenadas, una capa externa de entrada y salida, y el extractor como
única interfaz.

- **A favor:** casi todos los beneficios de prueba de la opción elegida con la mitad de los
  archivos; se explica en un minuto. Era la opción de menor costo para este tamaño.
- **En contra:** la lectura de documentos y las tres salidas no quedan detrás de
  interfaces; cambiarlas exige tocar la capa externa.
- **Por qué no:** se prefirió que todas las dependencias externas, no solo el extractor,
  quedaran detrás de puertos, y que la dirección de dependencias fuera explícita y
  verificable. El núcleo funcional no se perdió: es el dominio de la opción elegida.

### Tres puertos en lugar de cinco

Un solo puerto de salida que recibe el resultado completo, con las decisiones como datos.

- **A favor:** menos interfaces; el caso de uso no tendría llamadas con efecto.
- **En contra:** el log solo existiría si la corrida termina.
- **Por qué no:** con el log como puerto propio, cada decisión se registra en el momento y
  el archivo conserva lo decidido aunque la corrida se interrumpa.

## Consecuencias

**Positivas**

- Las reglas se prueban sin disco, y el caso de uso se prueba con adaptadores en memoria.
- Cambiar de extractor es cambiar una línea en la raíz de composición.
- Ningún extractor, presente o futuro, puede saltarse la validación de evidencia.
- Agregar una fuente (PDF) o una salida (CSV) no toca el dominio ni el caso de uso.

**Negativas**

- Doce módulos y unas 1.500 líneas, con comentarios, para un problema que cabe en un
  archivo. Seguir un dato de punta a punta exige abrir varios.
- Cinco puertos para un único juego real de adaptadores es abstracción que hoy no se usa
  entera.
- El caso de uso hace llamadas con efecto al log mientras calcula, así que sus pruebas
  necesitan dobles que capturen esas llamadas.

**Cuándo revisarla**

Si el sistema se quedara en este alcance y nadie agregara fuentes ni salidas, convendría
plegarlo al núcleo funcional con un solo punto de extensión.
