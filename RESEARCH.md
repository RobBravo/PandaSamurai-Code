# PandaSamurai Code · Investigación técnica

**Versión 0.1 · Revisión documental del 8 de diciembre de 2026**

## Punto de partida

La ficha de Qwen documenta un contexto nativo de 262.144 tokens, modo de razonamiento y ejemplos de uso de herramientas por motor. Ollama publica el identificador `qwen3.5:9b` y ejemplos de su API de chat. El máximo declarado por el modelo describe su capacidad de contexto. En el equipo objetivo, el límite operativo se medirá con la variante cuantizada, la caché y las aplicaciones abiertas. [Ficha oficial de Qwen](https://huggingface.co/Qwen/Qwen3.5-9B) · [Modelo en Ollama](https://ollama.com/library/qwen3.5:9b)

La recomendación inicial es utilizar Ollama para reducir la integración inicial y probar una variante de 4 bits. El nombre, cuantización, plantilla, versión de Ollama y digest del modelo se confirmarán en el entorno antes de aceptar resultados. Un artefacto comprimido cercano al límite de VRAM puede provocar descarga parcial a CPU al sumar caché y consumo del escritorio. [Familia de modelos en Ollama](https://ollama.com/library/qwen3.5)

## Herramientas y reutilización

| Referencia | Qué aporta | Decisión inicial |
|---|---|---|
| [OpenCode](https://github.com/anomalyco/opencode) y [guía de Ollama](https://docs.ollama.com/integrations/opencode) | Agente de terminal con integración local | Usarlo como baseline de agente completo |
| [Permisos de OpenCode](https://opencode.ai/docs/permissions/) | Políticas de herramientas y separación de análisis y edición | Comparar el diseño y verificar que el baseline use permisos equivalentes |
| [Aider con Ollama](https://aider.chat/docs/llms/ollama.html) | Flujo asistido de edición y configuración explícita del contexto | Evaluarlo como referencia de ergonomía y eventual baseline de edición |
| [llama.cpp](https://github.com/ggml-org/llama.cpp) | Motor local con servidor compatible con API de OpenAI | Probarlo como segundo motor si Ollama presenta límites de latencia, memoria o herramientas |

La primera versión usa el motor como proceso externo e implementa su propio ciclo de contexto, permisos y verificación. Antes de incorporar código de terceros se revisarán la licencia de la revisión exacta, las dependencias y los avisos exigidos.

## Modelos de comparación

| Modelo | Pregunta |
|---|---|
| Qwen3.5-9B | ¿Completa tareas de mantenimiento con un perfil práctico de memoria y latencia? |
| Qwen3.5-4B | ¿Cuánto rendimiento se gana y cuánta calidad se pierde al reducir el tamaño? |
| Qwen2.5-Coder-7B | ¿Cómo se compara el modelo especializado que Roberto ya usa en tareas de código? |

Los dos tamaños de Qwen3.5 y el 7B de Qwen2.5-Coder aparecen en Ollama. La compatibilidad de herramientas se registra por combinación específica de modelo, motor y configuración antes de incluirla en la comparación principal. [Qwen3.5](https://ollama.com/library/qwen3.5) · [Qwen2.5-Coder](https://ollama.com/library/qwen2.5-coder)

## Hipótesis que guían la implementación

1. **Selección de contexto.** Rutas explícitas, identificadores y coincidencias léxicas pueden cubrir tareas localizadas con menor latencia que incluir archivos completos. Medir con el mismo modelo y las mismas tareas.
2. **Herramientas acotadas.** Esquemas cortos, resultados limitados y un reintento para reparar formato pueden aumentar la proporción de llamadas útiles. Registrar aceptación en el primer intento y después de reparar.
3. **Razonamiento.** El modo directo puede reducir tiempo en tareas simples. El razonamiento puede ayudar en tareas de varios archivos. Medir las dos variantes en el mismo presupuesto.
4. **Cuantización y contexto.** Modificar un factor por corrida. Medir primer token, generación, memoria, offload y éxito antes de recomendar un perfil.
5. **Editores.** Comparar primero diff unificado con lectura dirigida. Considerar reemplazo estructurado solo si los errores de formato del diff dominan los fallos.

La documentación pública respalda la disponibilidad de los candidatos. Todos los resultados de rendimiento, compatibilidad operativa y comportamiento del agente quedan pendientes de medición local.
