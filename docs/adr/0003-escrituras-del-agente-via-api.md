# ADR-0003: El agente lee por MCP en solo lectura y escribe solo a través de la API

- Estado: Aceptada
- Fecha: 2026-12-09

## Contexto
Conectamos agentes de IA a la base de CaféDMC con servidores MCP. Hay incidentes reales de agentes
que borraron bases o filtraron datos por inyección de instrucciones (tríada letal: datos privados +
contenido no confiable + canal de salida). Los nombres de clientes son contenido no confiable.

## Decisión
- `cafe-db` abre SQLite en `mode=ro`, con autorizador que solo permite lectura, una sola sentencia
  SELECT/WITH, máximo 50 filas, 2 s por consulta, emails enmascarados y auditoría en
  `logs/auditoria.jsonl`.
- Toda escritura (`crear_pedido`, `anular_pedido`) llama a la API, donde viven las reglas de negocio.
- `cafe-archivos` solo lee dentro del repo y bloquea `.env`, `.git`, `.venv`, `data/`, `logs/`, `.chroma/`.
- Ningún servidor tiene canal de salida externo (correo, red): se rompe una pata de la tríada.

## Consecuencias
- (+) Aunque fallen las validaciones de texto, el motor (capa 1) impide escribir.
- (+) Una sola fuente de reglas de negocio: el agente no puede saltarse el control de stock ni de estados.
- (+) La auditoría permite investigar qué pidió el agente y refinar prompts y AGENTS.md.
- (−) Las escrituras requieren la API corriendo (uvicorn).
- (−) El agente aún tiene herramientas propias (terminal); por eso `.claude/settings.json` niega leer
  `.env` y `data/`, y los comandos requieren aprobación humana.

## Alternativas consideradas
- Validar que la consulta empiece con SELECT: insuficiente (`WITH x AS (...) DELETE ...`).
- Usuario de base con permisos de solo lectura: SQLite no tiene usuarios; sería la opción con PostgreSQL.
