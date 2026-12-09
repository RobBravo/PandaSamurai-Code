# Fase 1 · Primer cambio verificable

La primera tarea corrige un analizador sintético de líneas delimitadas por `&&` para conservar campos vacíos. El piloto usa Python 3.12, Git y la API local de Ollama con el digest validado en la Fase 0, 4096 tokens de contexto y razonamiento activado.

## Flujo

1. Crear una copia desechable del repositorio sintético con una referencia inicial en Git y un verificador externo al área editable.
2. Comprobar el fallo original. Implementar `inspect` para mostrar texto rastreado y acotado y `change` para proponer una edición en una ruta autorizada explícitamente. Conservar el diagnóstico de la Fase 0.
3. Enviar al modelo la tarea y el fragmento, con una herramienta nativa de propuesta que acepte una sustitución textual de coincidencia única. El cliente construye y valida el diff a partir de los bytes originales y de la propuesta. Eso conserva el formato del archivo y evita interpretar rutas o cabeceras producidas por el modelo.
4. Guardar la propuesta para revisión, con ruta, raíz, hash original y SHA-256 del diff. Mostrar el diff. Aplicar solo cuando se indique la huella exacta aprobada y el archivo siga coincidiendo con el original. Volver a validar al aplicar. Ejecutar el perfil explícito de pruebas sin intérprete de shell y mostrar código de salida, duración y salida acotada.
5. Una vez hecha la prueba en vivo, contrastar el diff real de Git con el aprobado. Verificar también rechazo de rutas fuera de raíz y puntos de reanálisis, propuesta inválida, aprobación incorrecta, archivo cambiado y prueba fallida.

La edición inicial se limita a un archivo UTF-8 rastreado de un repositorio sintético. El modo de propuesta es de solo lectura sobre el objetivo. Las búsquedas generales, altas de archivos y matriz comparativa quedan para ampliaciones posteriores.

## Evidencia del piloto

- Python 3.12.2, Git 2.45.0 para Windows y Ollama 0.40.21. El perfil 4K con razonamiento activado generó una llamada estructurada válida.
- `phase1.py inspect` leyó `parser.py` y rechazó una ruta fuera de la raíz. El verificador detectó los tres casos de campos vacíos que fallan en el archivo original.
- `phase1.py change` guardó la propuesta real en `.ai/phase1-pilot/proposal.json`, con SHA-256 de diff `77f9c67a9943fbc17c6652dbb209275f2241ef31f5212e7ff5c719a489e989cb`. El hash del original coincidió con el de la propuesta y el repositorio sintético siguió limpio hasta la aplicación.
- La suite de Python pasó con seis pruebas, incluidas la aprobación incorrecta, la manipulación del diff y un JSON inválido.

## Cierre de la Fase 1

Con la aprobación explícita del usuario, la CLI aplicó el diff a `parser.py` en el repositorio sintético. Git reportó ese archivo como el único modificado y su diff unificado coincidió byte por byte con la propuesta. El perfil `parser` pasó sus seis casos, con código de salida 0 y una duración de 73,29 ms. La suite pasó sus seis pruebas y `git diff --check` terminó con código 0. El detalle está en el archivo local `.ai/phase1-pilot/apply-result.json`.

Git indicó que su configuración puede convertir LF a CRLF en una futura escritura de la copia de trabajo. El verificador incluyó ambos finales de línea como entradas.
