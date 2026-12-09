# PandaSamurai Code · Acta del proyecto

**Versión 0.1 · Diseño inicial · 8 de diciembre de 2026**

## Visión

PandaSamurai Code será un agente de programación local para desarrolladores que trabajan con hardware modesto y necesitan mantener su código en su equipo. El producto empieza con Qwen3.5-9B y un orquestador que selecciona contexto, valida acciones y verifica cambios con pruebas. El resultado esperado es completar tareas pequeñas de un repositorio con evidencia que el usuario pueda revisar.

El primer usuario de referencia trabaja en Windows con un i5-11400, 32 GB de RAM y una RTX 3050 de 8 GB. Los primeros casos representan trabajo de ingeniería de datos y mantenimiento de software en Python, SQL Server y PHP.

## Alcance del MVP

- CLI para diagnosticar la configuración local, analizar un repositorio y proponer cambios revisables.
- Ollama como primer motor de inferencia y Qwen3.5-9B como modelo principal.
- Búsqueda y lectura dirigidas dentro del proyecto, propuesta de diff y aplicación previa aprobación.
- Verificación con perfiles de pruebas configurados explícitamente y autorizados por el usuario.
- Resumen con archivos afectados, resultados de pruebas y motivo de detención.
- Evaluación repetible con repositorios sintéticos y comparación contra OpenCode y un flujo de una sola llamada.

Las primeras tareas deben caber en uno a tres archivos. La CLI para Windows es el primer objetivo. Las integraciones con IDE, el soporte multiplataforma y el segundo motor de inferencia quedan para fases posteriores.

## Diferenciación y medidas de éxito

| Propuesta | Cómo se comprueba |
|---|---|
| Menor dependencia de grandes ventanas | Comparar selección de fragmentos a 4K, 8K y 16K con el mismo modelo |
| Ciclo de trabajo útil con 8 GB de VRAM | Medir éxito, latencia, RAM, VRAM y descarga parcial a CPU en el equipo de referencia |
| Privacidad operativa | Ejecutar una evaluación con artefactos previamente instalados, red externa bloqueada y tráfico local observado |
| Cambios controlados | Verificar que el diff aplicado coincida con el aprobado y que las pruebas se reporten con sus códigos de salida |
| Aporte del orquestador | Medir la diferencia frente a una sola llamada con el mismo modelo |

## Fases y entregables

1. **Fase 0. Factibilidad.** Fijar versiones, probar el contrato de inferencia y de herramientas con Qwen3.5-9B, y medir primer perfil a 4K y 8K.
2. **Fase 1. MVP.** Completar un cambio en un repositorio sintético de principio a fin, con inspección, propuesta, aprobación y verificación.
3. **Fase 2. Evaluación.** Ejecutar la matriz comparativa y decidir si el producto mejora la tasa de resolución o el costo operativo frente a los controles.
4. **Fase 3. Distribución.** Empaquetar para Windows, documentar instalación y reevaluar portabilidad según los resultados.

El cierre de la Fase 0 exige respuestas válidas de chat y de herramientas, identificación inequívoca del modelo y datos medidos de memoria y tiempo. Si el 9B no admite un perfil práctico en GPU, se evalúa la descarga parcial a CPU y se compara con el 4B usando las mismas tareas.

## Documentos asociados

- [Arquitectura](ARCHITECTURE.md)
- [Investigación técnica](RESEARCH.md)
- [Especificación del benchmark](BENCHMARK_SPEC.md)
