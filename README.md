# PandaSamurai Code

<p align="center">
  <img src="logo.svg" alt="Logotipo de PandaSamurai Code: un panda con sombrero samurái y dos espadas">
</p>

PandaSamurai Code es un agente local de programación para inspeccionar repositorios, proponer cambios revisables y verificar su aplicación. El MVP usa Ollama con Qwen3.5-9B y está orientado primero a Windows.

## Requisitos

- Python 3.12.2 o compatible, con `pytest` instalado.
- Node.js 18 o posterior.
- Ollama ejecutándose en `http://127.0.0.1:11434`, con el modelo `qwen3.5:9b` disponible (para la Fase 0).
- Git.

## Comandos principales

Desde la raíz del repositorio:

```powershell
# Ejecutar la evaluación de la Fase 0 (opcionalmente con razonamiento)
node phase0.mjs
node phase0.mjs --think

# Inspeccionar un archivo con la CLI de la Fase 1
python phase1.py inspect --repo . --file parser.py

# Ejecutar las pruebas automatizadas
python -m pytest
```

La Fase 0 comprueba el contrato local de chat y herramientas y perfila los contextos 4096 y 8192. La Fase 1 genera propuestas para `parser.py`; la aplicación requiere una propuesta y una aprobación explícita.

## Documentación

- [Acta del proyecto](PROJECT_CHARTER.md)
- [Arquitectura](ARCHITECTURE.md)
- [Investigación técnica](RESEARCH.md)
- [Especificación del benchmark](BENCHMARK_SPEC.md)
