# Fase 2 · Piloto de evaluación

El primer piloto de la serie B compara PandaSamurai Code con una sola llamada a Ollama sobre dos variantes del analizador sintético. Ambas rutas reciben el mismo fragmento de `parser.py` y la misma tarea, usan el mismo modelo y se juzgan con el verificador externo de la Fase 1.

| Variante | Defecto | Resultado esperado |
|---|---|---|
| Campos vacíos | El analizador descarta campos vacíos | Conserva campos vacíos iniciales, intermedios y finales |
| Espacios | El analizador recorta espacios que pertenecen a los datos | Elimina solo el terminador de línea y conserva los espacios |

Se fija el punto de partida de PandaSamurai Code en `53eb84f`, Ollama 0.40.21 y `qwen3.5:9b` `Q4_K_M`, digest `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`, perfil 4K y razonamiento activado. Cada propuesta se genera sobre una copia limpia y desechable. Se registra su huella antes de aplicar y se comprueba que el diff real queda dentro de la única ruta autorizada. La recepción de la aprobación se excluye de la duración automatizada.

La ronda piloto usa una repetición por variante y configuración. La evaluación principal requiere la matriz, las repeticiones y las comprobaciones de privacidad descritas en [el protocolo](../BENCHMARK_SPEC.md).

## Primera ronda de la serie B

Antes de la ronda, el modelo pasó una solicitud de calentamiento en 4K. El arranque desde el estado descargado tardó 9,80 s para esa solicitud de control, con 4,40 s de carga reportada por Ollama.

| Variante | PandaSamurai | Llamada directa |
|---|---|---|
| Campos vacíos | Falló al producir una llamada nativa de cambio | Falló al producir un objeto válido de sustitución |
| Espacios | Propuesta en 18,23 s y seis casos aprobados | Propuesta en 24,80 s y seis casos aprobados |

Los tiempos de la tabla corresponden a la generación de propuestas de la variante de espacios. El primer registro no incluye duración para las dos propuestas fallidas. La llamada directa en la variante de espacios registró 74 tokens de entrada y 761 de salida. Para las otras filas esos recuentos no se observaron. Las lecturas de VRAM fueron puntuales, no picos muestreados.

El usuario aprobó las dos propuestas para espacios. Cada una se aplicó exclusivamente a `parser.py` en su respectiva copia sintética. Ambos diffs de Git coincidieron con el SHA-256 aprobado y el verificador independiente aprobó sus seis casos en cada copia. Cada configuración obtuvo un éxito en dos intentos. Con una sola medición exitosa por configuración, la diferencia de tiempo observada es exploratoria.

Los archivos de trabajo y los registros crudos siguen en `.ai/phase2-pilot/`. El [registro de los cuatro intentos](phase2-pilot-results.jsonl) se puede compartir y contiene las huellas de los diffs y la verificación independiente. La primera versión del arnés sobrescribía el registro de aplicación al invocarlo por segunda vez. El registro compartido conserva el resultado de ambos diffs mediante una nueva verificación independiente de las copias aplicadas. El arnés corregido conserva las entradas anteriores al registrar nuevas aplicaciones. La suite del proyecto pasó diez pruebas.

## Diagnóstico de la variante de campos vacíos

Se repitieron ambas solicitudes con el mismo código, prompt, modelo, contexto, semilla, temperatura y formato por configuración. Con 1024 tokens de salida, ambas terminaron con `done_reason: length` después de generar los 1024 tokens. Al cambiar únicamente el límite a 2048, PandaSamurai emitió una llamada nativa válida con 1132 tokens de salida y la llamada directa emitió un objeto de sustitución válido con 1160 tokens. Las dos sustituciones se pudieron aplicar a una copia en memoria y analizar como sintaxis Python. Este diagnóstico no ejecutó las propuestas ni modifica el resultado de la ronda inicial. [Metadatos del diagnóstico](phase2-variant-a-diagnostics.jsonl)

Una repetición a través del arnés produjo diffs revisables en 34,98 s y 33,29 s, respectivamente. La revisión detectó que ambas propuestas retiraban un solo carácter al final y dejaban `\r` en las líneas con CRLF. Se conservaron los dos diffs sin aplicarlos. La variante A ahora especifica que CRLF es un terminador de dos caracteres y que un CR o LF aislado es un terminador de un carácter. Este ajuste se aplica por igual a ambas rutas y se registra como un cambio de prompt posterior al piloto.

Con la instrucción aclarada y el límite de 2048, PandaSamurai produjo en 20,88 s un diff que distingue CRLF, LF y CR al final de la línea. La llamada directa agotó los 2048 tokens y no produjo un objeto válido.

El usuario aprobó la propuesta de PandaSamurai. La CLI la aplicó solo en `parser.py` de su copia sintética y el diff de Git coincidió con el SHA-256 aprobado `3a24dee064e575ab4e4662af5baee851817785fdde88a6b04f1d5386e30790d9`. Pasaron seis casos del verificador y cinco comprobaciones adicionales, incluidos CRLF, LF, CR, terminadores consecutivos y espacios significativos. Esta repetición da un éxito de un intento para PandaSamurai y cero de uno para la llamada directa. Es una ronda posterior con un prompt y presupuesto específicos. [Resultados de la variante A](phase2-variant-a-results.jsonl)

### Segunda repetición y diagnóstico del presupuesto

El 12 de diciembre de 2026, PandaSamurai generó el mismo diff en 21,16 s sobre una copia nueva, con el mismo prompt, digest, semilla, temperatura, razonamiento, contexto de 4096 y presupuesto de 2048 tokens. La copia quedó intacta tras preparar la propuesta. El usuario aprobó explícitamente el SHA y se aplicó como `A-agent-r2`. La fila efectiva quedó `applied` con código 0, el alcance independiente confirmó que solo cambió `parser.py`, el SHA del diff aplicado coincidió con el aprobado y el verificador pasó seis casos y cinco controles adicionales (CRLF, LF, CR, terminadores consecutivos y espacios significativos). Las suites del proyecto pasaron 4 pruebas focalizadas y 17 completas. La observación de tráfico real sigue pendiente.

El control determinista de cancelación confirma que la interrupción se propaga, no guarda propuesta y deja `parser.py` y Git intactos.

La llamada directa se repitió como diagnóstico con un presupuesto de 3072 tokens y los demás parámetros del perfil anterior. Consumió los 3072 tokens de salida y 91 de entrada, con `done_reason: length`. En 89,96 s no entregó un objeto de sustitución válido. Este intento usa un presupuesto distinto del perfil comparativo de 2048. [Resultados de la variante A](phase2-variant-a-results.jsonl)

## Reproducción

```powershell
python benchmark_phase2.py prepare --out .ai/phase2-pilot/repeticion --repeats 1
```

`prepare` guarda métricas JSONL y propuestas con su diff sin tocar los archivos rastreados de las copias. Para aplicar una propuesta revisada, `apply` recibe el archivo de métricas, el identificador de la corrida y el SHA-256 aprobado. El arnés rechaza endpoints distintos de Ollama en loopback, redirecciones y cambios fuera de `parser.py`.

Para repetir solo A con la instrucción de terminadores aclarada y el presupuesto de salida de 2048 tokens:

```powershell
python benchmark_phase2.py prepare --out .ai/phase2-pilot/repeticion-a --repeats 1 --variant A --prediction-tokens 2048
```

El valor predeterminado sigue siendo 1024 en la CLI y en el arnés. La suite pasó 16 pruebas, incluidas las comprobaciones del presupuesto efectivo y del filtro de variantes.

## Preflight de OpenCode

OpenCode 2.4.5 envió solicitudes de diagnóstico a Ollama local desde un entorno de trabajo desechable. La primera petición fue rechazada porque `reasoning` se envió como booleano. Con `reasoning_effort: "medium"` se superó la validación de ese campo, pero Ollama rechazó el prompt del cliente por exceder el contexto disponible de 4096 tokens. El preflight no produjo una respuesta del asistente, por lo que la serie A sigue sin corridas evaluables. Una prueba posterior debe encontrar el primer contexto que admita el prompt de OpenCode y medir ambos clientes con ese mismo contexto. [Compatibilidad de Ollama con OpenAI](https://docs.ollama.com/api/openai-compatibility#v1chatcompletions)

En el segundo preflight se usó una instancia temporal de Ollama 0.40.21, enlazada a loopback y con un contexto configurado de 8192 tokens. Un proveedor explícito de OpenCode apuntó a esa instancia. `/api/ps` confirmó el mismo digest de Qwen3.5-9B, un contexto efectivo de 8192 y 5 744 749 444 bytes de VRAM reportados por Ollama. El prompt sintético recibió un HTTP 400 por superar el contexto tras 116,72 s. Un reintento con un agente mínimo también recibió HTTP 400, en 26,59 s. La instancia temporal se detuvo al terminar.

Con el mismo servidor temporal configurado a 16K, OpenCode devolvió exactamente `WARM-OK` en 59,04 s. Reportó 10 156 tokens de entrada, 46 de salida y cero tokens de razonamiento en su contador, aunque la petición solicitaba `reasoning_effort: "medium"`. Ollama confirmó contexto efectivo de 16 384, el mismo digest y 5 744 046 897 bytes en VRAM de 6 687 408 779 bytes cargados. La prueba establece una configuración funcional para un prompt sintético. La serie A sigue pendiente de ejecutar ambos clientes con una tarea, un contexto y reglas equivalentes.

El 12 de diciembre se probó la variante de campos vacíos en OpenCode 2.4.5 con una copia limpia, el código sintético incluido en el mensaje y una solicitud de propuesta en JSON. Ollama confirmó el mismo digest y 16 384 tokens de contexto efectivo. La primera respuesta reportó 10 187 tokens de entrada y 567 de salida. OpenCode intentó cinco llamadas de herramienta. La política bloqueó cuatro, y `execute` devolvió un error de sintaxis sin llamadas internas. Después de dos reintentos por un error de XML, se detuvo la corrida. No se obtuvo una propuesta y Git confirmó que la copia quedó limpia. Los límites de herramientas de este diagnóstico difieren del flujo de PandaSamurai. [Resultados de OpenCode](phase2-opencode-results.jsonl)

## Controles de aplicación y rutas

Las pruebas de control comprueban que la CLI deja intacta una edición concurrente, rechaza una aplicación sin aprobación y bloquea una junction de Windows que apunta fuera del repositorio. La prueba de la junction fallaba antes del cambio: la inspección leía el archivo sintético externo. La CLI ahora comprueba cada componente con `lstat()`, que permite detectar el punto de reanálisis antes de seguirlo. El verificador confirmó que el archivo externo queda intacto. La suite completa pasó 13 pruebas.

Queda pendiente la prueba separada de privacidad con observación de conexiones durante el ciclo completo. En esta sesión PktMon devolvió acceso denegado y el entorno restringido rechazó el enlace de un servidor HTTP sintético en 127.0.0.1:11434. Los registros del servidor Ollama confirmaron solicitudes por loopback, con la nube desactivada. La observación del tráfico externo sigue pendiente.
