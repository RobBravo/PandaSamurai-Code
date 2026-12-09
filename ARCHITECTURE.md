# PandaSamurai Code · Arquitectura

**Versión 0.1 · Diseño propuesto**

## Componentes

| Componente | Responsabilidad |
|---|---|
| CLI | Resolver la raíz del proyecto, presentar el diff, recoger aprobación y mostrar resultados |
| Orquestador | Gestionar estados, llamadas al modelo y presupuesto de acciones |
| Constructor de contexto | Priorizar rutas citadas, coincidencias, símbolos y fragmentos con números de línea |
| Adaptador de inferencia | Enviar mensajes, declarar herramientas y normalizar respuestas del motor local |
| Herramientas de repositorio | Buscar, leer y consultar diferencias bajo la raíz autorizada |
| Aplicador de cambios | Validar el diff, comprobar el estado de los archivos y aplicar el cambio aprobado |
| Ejecutor de pruebas | Ejecutar perfiles configurados, capturar resultados y manejar límites de ejecución |

Se propone Python 3.12 para la CLI y el orquestador. La Fase 0 usará la API HTTP nativa de Ollama y un adaptador reemplazable. Git proporcionará el estado inicial y la validación de diffs. La búsqueda puede usar ripgrep cuando esté disponible y una implementación acotada en Python en caso contrario.

## Flujo de ejecución

~~~mermaid
flowchart TD
    T["Recibir tarea"] --> I["Inspeccionar archivos"]
    I --> D["Proponer diff"]
    D --> V{"Diff válido"}
    V -->|Sí| A{"Usuario aprueba"}
    V -->|Reintento disponible| I
    V -->|Presupuesto agotado| C["Cerrar con evidencia"]
    A -->|Sí| P["Aplicar y verificar"]
    A -->|No| C
    P --> C
~~~

La CLI tendrá tres puntos de entrada propuestos. `doctor` comprobará el endpoint, el modelo y un ciclo mínimo de herramientas sobre datos sintéticos. `inspect` analizará el repositorio en modo lectura. `change` generará un diff y podrá aplicarlo previa aprobación interactiva. Si las pruebas fallan, el agente mostrará la evidencia y podrá formular una nueva propuesta dentro del presupuesto. Cada revisión del diff requiere su propia aprobación.

## Contratos del orquestador

- Las herramientas de lectura reciben rutas relativas a la raíz y devuelven fragmentos UTF-8 acotados, con ruta y rango. Una respuesta estructurada inválida consume un intento de reparación y jamás dispara una acción.
- El modelo propone el cambio. El aplicador comprueba el aislamiento de rutas, el diff, la versión de cada archivo afectado y la identidad exacta del diff que el usuario aprobó. Una edición concurrente obliga a recalcular la propuesta.
- El MVP admite cambios de texto regulares en rutas rastreadas y altas de archivos de texto explícitas. Se rechazan renombres, borrados, cambios de permisos, modificaciones binarias y rutas ambiguas. Se conserva el formato de fin de línea cuando corresponda.
- El ejecutor acepta un identificador de perfil configurado por el usuario, traduce a ejecutable y argumentos, y usa un proceso sin intérprete de shell. La CLI informa directorio, comando, duración, salida acotada, timeout y código de salida.
- Estados de cierre iniciales: completado, propuesta pendiente, cambio rechazado, conflicto, verificación fallida, presupuesto agotado y error de inferencia. Un resultado completado exige evidencia de la verificación requerida por la tarea.

## Privacidad y límites de ejecución

El perfil inicial conecta únicamente con una dirección loopback explícita y deshabilita redirecciones externas, telemetría del agente y fallback a proveedores remotos. Los logs guardan métricas y nombres de eventos. El volcado de código, prompts o diffs requiere activación explícita. El endpoint local y el artefacto se fijan en la configuración para que el diagnóstico detecte cambios.

El contenido del repositorio y las salidas de herramientas se procesan como datos. La política del agente gobierna las acciones. Las rutas se comprueban contra la raíz canónica y se prueban enlaces simbólicos, junctions y otros puntos de reanálisis de Windows. Se excluyen ubicaciones de secretos, archivos ignorados y metadatos de Git. La lógica debe preservar cambios previos del usuario y evitar que una reversión sobrescriba cambios ajenos.

Los perfiles de prueba pueden ejecutar código del repositorio. La política de rutas del agente solo cubre sus propias herramientas. La evaluación sin transmisión externa requiere un entorno con red saliente bloqueada para el proceso de pruebas y el motor, manteniendo loopback. Las suites del MVP usan datos sintéticos y perfiles locales auditados.

## Presupuestos iniciales

- Perfil de partida a 4.096 tokens con una reserva de salida de 1.024 tokens. Escalar a 8.192 y después a 16.384 mediante medición.
- Máximo inicial de 12 llamadas a herramientas y dos propuestas por tarea. Una inferencia simultánea y 300 segundos de presupuesto automatizado, excluyendo la espera por aprobación.
- Incluir instrucciones, tarea, esquema de herramientas, historial útil, fragmentos y reserva de salida en el presupuesto. Registrar métricas que entregue el runtime y distinguir recuentos aproximados de medidos.
- Comparar razonamiento habilitado y deshabilitado si el perfil elegido expone ambas opciones. Conservar mensajes de herramientas según el contrato comprobado del motor.
