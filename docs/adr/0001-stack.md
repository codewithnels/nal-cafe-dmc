# ADR-0001: Stack tecnológico

- Estado: Aceptada
- Fecha: 2026-12-09

## Contexto
Equipo que sabe Python. Cada alumno ejecuta el sistema en su laptop, sin Docker. Los agentes de IA
(Claude Code, Antigravity, Codex) deben poder leer, probar y modificar el sistema con comandos únicos
y reproducibles.

## Decisión
Python 3.11+ con Poetry, FastAPI + Pydantic para la API, SQLite como base, Streamlit para la
pantalla, pytest para las pruebas y ruff para el estilo.

## Consecuencias
- (+) Un solo lenguaje y un solo comando para instalar (`poetry install`) y probar (`poetry run pytest`).
- (+) Los contratos Pydantic generan OpenAPI en `/docs`: el agente lee contratos, no intenciones.
- (+) SQLite es un archivo: cero instalación y una base temporal por prueba.
- (−) SQLite admite un solo escritor a la vez: no sirve para muchas escrituras concurrentes.
- (−) SQLite no valida claves foráneas por defecto: hay que activar `PRAGMA foreign_keys = ON`.
- (−) Streamlit es para pantallas internas simples, no para un frontend público a medida.

## Alternativas consideradas
- Django: trae ORM, admin y migraciones, pero más "magia" implícita y más código para un MVP de 5
  tablas; los contratos de API requieren DRF adicional.
- PostgreSQL: mejor concurrencia y permisos, pero exige un servidor instalado en cada laptop (o
  Docker). Reevaluar si hay varios servidores escribiendo o datos que no se pueden perder.
- requirements.txt + pip: sin lock automático ni grupos; menos reproducible para un agente.
