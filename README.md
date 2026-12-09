# nal-cafe-dmc · CaféDMC

Proyecto final del módulo *Arquitectura del sistema y ecosistema de agentes* (DMC Institute).
Repositorio de CaféDMC preparado para que un agente de IA lo entienda y lo modifique con acceso
seguro a la información: AGENTS.md + ADRs + C4, API con pruebas, 3 servidores MCP y RAG para código.

**Toda la operación está en [AGENTS.md](AGENTS.md).** Inicio rápido:

```bash
poetry install --with rag
poetry run python scripts/crear_db.py
poetry run pytest -q
poetry run python rag/indexar.py
poetry run python scripts/configurar_mcp.py   # genera .mcp.json y la config de Antigravity/Codex
claude                                        # aprueba cafe-archivos, cafe-db y cafe-contexto; /mcp
```

| Entregable | Dónde |
|---|---|
| Contexto para agentes | `AGENTS.md`, `CLAUDE.md`, `.claude/settings.json` |
| Decisiones de arquitectura | `docs/adr/` (0001 stack, 0002 monolito modular, 0003 escrituras vía API) |
| Diagramas C4 y ER | `docs/arquitectura.md` |
| Sistema | `db/schema.sql`, `scripts/crear_db.py`, `app/` (FastAPI), `ui/` (Streamlit), `tests/` |
| Servidores MCP | `mcp_servers/fs_server.py`, `db_server.py`, `rag_server.py` |
| RAG | `rag/indexar.py`, `rag/buscar.py`, `rag/evaluar.py` |
| Configuración y pruebas MCP | `scripts/configurar_mcp.py`, `scripts/probar_mcp.py` |
| Bitácora y demo | `docs/bitacora.md`, `docs/demo/` |
