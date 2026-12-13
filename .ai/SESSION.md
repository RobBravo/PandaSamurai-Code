# PandaSamurai Code · Fase 0

**Estado al 8 de diciembre de 2026 (Managua).** Fase 0 completada. Qwen3.5-9B aprobó el chat y el ciclo nativo de herramientas en 4K y 8K con el razonamiento activado.

## Resultados reales

Ollama 0.40.21, `qwen3.5:9b`, cuantización `Q4_K_M`, digest `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90` y SHA-256 de la plantilla `b507b9c2f6ca642bffcd06665ea7c91f235fd32daeefdf875a0f938db05fb315`.

| Contexto efectivo | Duración total | Pico RAM del equipo | Pico VRAM del equipo | Resultado |
|---|---:|---:|---:|---|
| 4096 | 14,392 s | 14,21 GiB | 7643 MiB | Aprobado |
| 8192 | 14,044 s | 14,20 GiB | 7627 MiB | Aprobado |

Ollama reportó `size_vram` igual a `size` en ambos perfiles. Cada corrida aprobada contiene tres respuestas válidas, una de chat, una llamada nativa y una respuesta final que incorpora el valor sintético. El resultado de 4K comienza con un modelo previamente cargado en 8K, y ambos perfiles incluyen una recarga por cambio de contexto.

- [Prueba con razonamiento activado](../phase0-results-thinking.jsonl), código de salida 0 y dos perfiles aprobados.
- [Prueba inicial con razonamiento desactivado](../phase0-results.jsonl), chat válido en ambos perfiles y ausencia de una llamada estructurada. En una repetición controlada en 8K, la solicitud idéntica devolvió un valor inventado con `think: false` y la llamada correcta con `think: true`.

## Evidencia local

- Se copiaron `ARCHITECTURE.md`, `BENCHMARK_SPEC.md`, `PROJECT_CHARTER.md` y `RESEARCH.md` desde `C:\workspace\pandasamurai-code`. Los cuatro hashes SHA-256 coinciden con los de sus originales.
- Windows 10.0.26300, Intel Core i5-11400, 34 187 792 384 bytes de RAM visible y NVIDIA GeForce RTX 3050 con 8192 MiB de VRAM y controlador 621.24. En la ejecución del diagnóstico se observaron 1201 MiB de VRAM en uso y 14 108 188 672 bytes de RAM ocupada antes de intentar la conexión.
- `/api/version` en `127.0.0.1:11434` devolvió `ECONNREFUSED`. La búsqueda del ejecutable, procesos y manifiestos en ubicaciones habituales no encontró una instalación local disponible. Docker no respondió en su socket y los intentos HTTPS hacia GitHub y el registro de Ollama fallaron desde la sesión.
- `node --check phase0.mjs` pasó en Node.js 26.7.0. La API simulada aprobó ambos perfiles con respuestas válidas. Una segunda ejecución rechazó un identificador incorrecto en 4K sin entregar el resultado de la herramienta y siguió con 8K. La ejecución real salió con código 1 y dejó el bloqueo en JSONL.
- En el reintento, WinGet identificó Ollama 0.40.21 y anunció la descarga del instalador. La conexión HTTPS directa al instalador y al registro del modelo falló. La política de la sesión rechazó la solicitud para ejecutar WinGet fuera del entorno restringido. La última comprobación del puerto 11434 siguió devolviendo conexión rechazada.

## Cómo repetir la prueba

Con [Ollama para Windows](https://docs.ollama.com/windows) activo en loopback y [`qwen3.5:9b`](https://ollama.com/library/qwen3.5:9b) instalado localmente, ejecutar desde la carpeta de trabajo:

```powershell
node phase0.mjs --think > phase0-results-thinking.jsonl
$LASTEXITCODE
```

El script usa datos sintéticos y el contrato de [chat](https://docs.ollama.com/api/chat) y [llamadas a herramientas](https://docs.ollama.com/capabilities/tool-calling) de Ollama. Registra versión del motor, digest, cuantización, SHA-256 de la plantilla y parámetros del modelo. Para cada perfil comprueba una respuesta de chat, una llamada a herramienta con argumentos exactos, el uso de su resultado y el contexto efectivo en [`/api/ps`](https://docs.ollama.com/api/ps). Mide duración, métricas del motor y el uso de RAM y VRAM del equipo con muestreo de un segundo y una lectura final.

El diagnóstico usa Node.js por estar disponible en el equipo. La arquitectura propone Python para la futura CLI. El piloto ejecuta 4K y 8K secuencialmente con semilla 42, temperatura cero, hasta 1024 tokens de salida y un límite de 300 segundos por perfil. `--think` activa el razonamiento y el modo por defecto lo desactiva. La respuesta HTTP sin streaming deja el tiempo al primer token como nulo. Los picos son muestras del equipo completo y pueden incluir otras aplicaciones. Las cargas pueden conservar estado del motor entre perfiles. Las mediciones frías, calientes y de privacidad tienen sus propios protocolos.

La [Fase 1](PHASE1.md) se completó con el perfil 4K y `think: true`. Quedaron registrados la propuesta generada por Ollama, el diff aprobado y aplicado, y los resultados del verificador.

## Guardado del proyecto

Guardar cada avance verificado en el proyecto local, registrar los cambios en Git y sincronizarlos con `origin` (`RobBravo/PandaSamurai-Code`). Comprobar el commit local y la referencia remota antes de dar por terminada la sincronización.

## Fase 2

El [piloto](PHASE2.md) de la serie B terminó con un éxito en dos intentos por configuración. Las dos propuestas aprobadas para espacios coincidieron con los diffs aplicados y pasaron los seis casos del verificador en sus copias sintéticas. Ambas rutas fallaron en la variante de campos vacíos. Sigue pendiente la matriz principal y la comparación con OpenCode.

Las pruebas de control de la Fase 2 cubren aprobación, edición concurrente y junctions de Windows. Se corrigió el acceso a través de una junction fuera de la raíz y la suite completa pasó 13 pruebas.

El preflight de OpenCode con el mismo digest de Qwen3.5-9B pasó a 16K; el mensaje de prueba consumió 10 156 tokens de entrada. La comparación completa con PandaSamurai sigue pendiente. El diagnóstico de la variante A confirmó truncamiento a 1024 tokens y permitió proponer cambios a 2048. Tras aclarar el requisito de CRLF, el diff aprobado de PandaSamurai pasó seis casos del verificador y cinco comprobaciones adicionales. La llamada directa agotó el presupuesto sin generar una propuesta. La suite del proyecto pasó 16 pruebas.

## Continuidad para mañana

### Estado remoto

El 12 de diciembre de 2026 se verificó que GitHub publicaba el commit `9cd7b3d2126b1390310d9367d7b71657ecd06ba5`. Se adelantó el `main` local a ese commit conservando el árbol de trabajo. Después de reconciliarlo, la suite completa volvió a pasar 16 pruebas con Python 3.12.2 y `-B -m pytest -q -p no:cacheprovider`. El usuario pidió que cada avance se guarde localmente y en remoto.

### Siguiente experimento

1. Verificar la segunda repetición de PandaSamurai tras recibir aprobación explícita del SHA-256 `3a24dee064e575ab4e4662af5baee851817785fdde88a6b04f1d5386e30790d9`. Preparó en 21,16 s el mismo diff que la primera, con 4096 de contexto y 2048 tokens de salida. La copia limpia y la propuesta están en `.ai/phase2-pilot/resume-20261212/agent/`. La primera repetición pasó seis casos del verificador y cinco controles independientes.
2. El diagnóstico directo a 3072 tokens agotó el presupuesto en 89,96 s sin producir diff. Conservar el resultado fuera del comparativo con 2048.
3. El primer diagnóstico sintético de OpenCode en 16K confirmó el contexto y el digest. Se detuvo después de cuatro llamadas bloqueadas, una llamada `execute` con error de sintaxis y dos reintentos del proveedor por XML. La copia quedó limpia y no hubo propuesta. Antes de comparar ambos clientes, verificar que el perfil de OpenCode cumpla los límites de herramientas previstos.
4. Ejecutar y documentar la suite de privacidad con la red externa bloqueada y observación de tráfico externo y loopback durante un ciclo sintético completo. El acceso a PktMon fue denegado en el entorno restringido.

Pedir el SHA explícito antes de aplicar propuestas pendientes. Mantener el flujo de aprobación.
