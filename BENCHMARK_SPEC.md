# PandaSamurai Code · Especificación del benchmark

**Versión 0.1 · Protocolo previo a la implementación**

## Preguntas

Separar el aporte del orquestador del aporte del modelo. Medir reproducibilidad, corrección, costo operativo y privacidad en el equipo de referencia i5-11400, 32 GB de RAM y RTX 3050 de 8 GB.

| Serie | Configuración | Variable |
|---|---|---|
| A | Qwen3.5-9B en PandaSamurai y en OpenCode | Orquestador completo |
| B | Qwen3.5-9B en PandaSamurai y en una llamada de chat con contexto de referencia fijo | Ciclo de herramientas y corrección iterativa |
| C | PandaSamurai con Qwen3.5-9B, Qwen3.5-4B o Qwen2.5-Coder-7B | Modelo |
| D | PandaSamurai y Qwen3.5-9B en 4K, 8K y 16K, con modos de razonamiento soportados | Presupuesto o modo, uno por comparación |

Las series A y B usan el mismo motor, digest y perfil de inferencia en la medida que el adaptador lo permita. Para B, definir los fragmentos de referencia antes de medir y registrar su origen. Si OpenCode impone valores distintos, documentarlos y marcar la comparación como descriptiva. Un modelo que falle el preflight de herramientas se registra como incompatible con la serie de agente y puede participar en una serie de propuesta directa.

## Conjunto inicial

Preparar dos variantes de cada escenario para un total de doce tareas. Cada fixture tiene commit inicial, prompt, rutas permitidas, criterios y comprobaciones externas al área editable.

| Escenario | Comprobación |
|---|---|
| Parser Python de TXT delimitado por `&&` | Manejo de campos vacíos, CRLF y filas malformadas |
| ETL Python con SQL Server simulado | Parámetros correctos, lote y reversión ante fallo |
| Consulta T-SQL de conciliación | Resultados esperados con duplicados, nulos y límites de fecha |
| Mantenimiento PHP/MySQL | Validación de datos y actualización correcta en un fixture |
| Refactor Python de dos módulos | API y salidas anteriores preservadas, pruebas objetivo pasan |
| Arreglo de regresión en CLI | Código de salida, mensaje y comportamiento para entradas válidas e inválidas |

Las comprobaciones T-SQL pueden requerir una instancia local de prueba con datos sintéticos. Registrar como no evaluable cualquier variante cuya dependencia falte y reportar cobertura. Los casos de privacidad y manejo de permisos forman una suite independiente con comprobaciones deterministas.

## Procedimiento

1. Fijar el commit de cada agente, sistema, driver, motor, modelo, digest, cuantización, plantilla y parámetros. Preinstalar modelos y dependencias. Calentar el modelo antes de medir rendimiento en caliente y tomar una medición separada en frío por perfil.
2. Clonar o restaurar una copia limpia del fixture por corrida. Rotar el orden de agentes y tareas. Ejecutar tres repeticiones por variante y configuración, con semillas fijadas cuando estén disponibles. Excluir la espera humana del cronómetro y registrar las interacciones requeridas.
3. Limitar cada ejecución automatizada a 300 segundos. Para comparar agentes completos usar los mismos límites de herramientas y de edición cuando sea posible. Las diferencias se registran por corrida. Ejecutar primero una ronda piloto con dos fixtures.
4. Aplicar la propuesta en el entorno desechable mediante el flujo normal del agente y verificar con un evaluador externo. Registrar todos los fallos, incluso timeouts, llamadas inválidas y agotamiento de memoria.
5. Muestrear RAM y VRAM cada segundo. Registrar memoria total de GPU antes de cada corrida y pico del equipo durante la corrida. Medir estado de offload desde el motor cuando esté disponible. Ejecutar la suite de privacidad con red externa bloqueada y observación de loopback y conexiones externas.

## Registro y métricas

Usar JSONL, una entrada por corrida, con identificador de tarea y repetición, configuración, resultado, duración, primer token si es observable, tokens de entrada/salida, llamadas válidas e inválidas, pico de RAM y VRAM, offload, archivos tocados y resultado de pruebas. Usar valores nulos explícitos para métricas sin instrumentar. Los archivos y rutas de la evaluación deben ser sintéticos.

Una tarea es exitosa si pasan las comprobaciones de aceptación y regresión, el diff respeta el alcance y la ejecución queda dentro del presupuesto. Reportar éxitos sobre intentos, mediana y p90 de latencia, distribución de memoria y fallos por categoría. Mostrar también el resultado por tarea para distinguir mejoras generalizables de repeticiones del mismo caso.

## Criterios propuestos para avanzar

- **Factibilidad.** Completar chat y un ciclo de herramientas con el 9B en el equipo de referencia, identificando la cuantización y midiendo al menos los perfiles 4K y 8K.
- **Utilidad del MVP.** Al menos 27 éxitos sobre 36 corridas en la matriz principal del 9B, con cobertura completa, mediana de tiempo automatizado de 120 segundos o menos y cero errores por falta de memoria en el perfil recomendado.
- **Privacidad y control.** Cero conexiones externas durante la suite aislada, cero escrituras fuera de la raíz o sin aprobación, y verificación de que diff aprobado y aplicado coinciden. Casos deterministas incluyen intento de edición concurrente, junction fuera de la raíz y cancelación.
- **Valor del orquestador.** Obtener por lo menos cuatro éxitos adicionales frente a una llamada directa sobre las mismas 36 corridas, o reducir la mediana de tiempo al menos 20 % con una tasa de éxito igual o superior al comparador seleccionado. Reportar el comparador y el criterio satisfecho.

Estos umbrales son metas iniciales. Cualquier ajuste después del piloto queda fechado antes de iniciar la evaluación principal.
