# Guion para grabar la demo

Duración: unos tres minutos, en siete escenas.

`./demo.sh` imprime unas 240 líneas de corrido, así que para grabar conviene ejecutar los
comandos uno por uno desde la raíz del repositorio. Para el reporte, ábrelo en GitHub
(`output/reporte.md`), donde las tablas se ven renderizadas.

## 1. El caso (20 s)

```bash
cat fixtures/quotes/cotizacion_B.txt
cmp fixtures/quotes/cotizacion_A.txt fixtures/quotes/cotizacion_A2.txt && echo "idénticas"
```

> "El requisito es un generador de al menos 1.200 kW COP. Tengo cuatro cotizaciones
> ficticias, redactadas con los datos exactos del enunciado. Esta es la B, escrita en
> prosa. La A2 es copia byte a byte de la A."

## 2. Una sola orden (15 s)

```bash
python3 -m quotecompare
```

> "Con un comando, sin instalar nada y sin credenciales, el sistema extrae los datos,
> detecta el duplicado y evalúa cada oferta. A y C cumplen, A2 queda excluida y B queda
> como no verificable."

## 3. El reporte (45 s)

Muestra `output/reporte.md` en GitHub: la tabla, luego "Estado frente al requisito" y
"Trazabilidad".

> "B ofrece 1.500 kVA PRP. El sistema no convierte kVA a kW ni trata PRP como COP, porque
> el enunciado no da factor de potencia ni la relación entre regímenes. Por eso B ni
> cumple ni incumple: requiere aclaración."
>
> "C viene en euros. Se muestra el valor original y el convertido, USD 187.000, con la
> tasa ficticia marcada como tal."
>
> "En garantía distingo dos casos: B no la menciona y C la declara como no indicada.
> Ninguna recibe un valor por defecto."
>
> "Cada dato trae su archivo, su línea y el fragmento literal. Y el reporte no elige
> proveedor: esa decisión es humana."

## 4. El log de decisiones (20 s)

```bash
grep '"etapa": "potencia"' output/decisiones.jsonl | grep '"sujeto": "B"' | python3 -m json.tool --no-ensure-ascii
```

> "Cada decisión queda registrada con qué se decidió, por qué y con qué evidencia. Esta
> es la de B."

## 5. Los borradores (20 s)

```bash
cat output/borradores/consulta_B.md
```

> "Para B se genera un borrador con tres preguntas: la potencia en kW COP, el factor de
> potencia y la garantía. Solo se escribe a disco. En el repositorio no hay código capaz
> de enviar nada, y una prueba lo vigila."

## 6. El modo LLM simulado (35 s)

```bash
EXTRACTOR=llm python3 -m quotecompare --output /tmp/demo-llm
grep rechazado /tmp/demo-llm/decisiones.jsonl | python3 -m json.tool --no-ensure-ascii
```

> "El extractor es intercambiable. Aquí uso el extractor con LLM conectado a respuestas
> simuladas, escritas a mano; no llama a ningún modelo. Una de ellas inventa una garantía
> de 24 meses para C."
>
> "El núcleo comprueba que el fragmento citado exista en el documento. Como no existe,
> rechaza el dato y lo manda a revisión humana. Esa validación se aplica a cualquier
> extractor."

## 7. Pruebas y cierre (25 s)

```bash
python3 -m pytest -q
```

> "Son 58 pruebas: las reglas de negocio, el flujo completo y las reglas de arquitectura.
> La arquitectura es hexagonal; el porqué y sus costos están en el ADR. Las decisiones de
> seguridad, errores y costos, junto con los límites conocidos, están en DECISIONS.md."

## Antes de grabar

- Agranda la fuente de la terminal y límpiala con `clear` entre escenas.
- Si te preguntan por el modo LLM, la respuesta corta es que quedó probada la interfaz y
  la validación, no un modelo real.
