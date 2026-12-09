# CaféDMC

Sistema de pedidos de una cafetería: catálogo con precio y stock, pedidos que validan stock y calculan
el total. API FastAPI + pantalla Streamlit + SQLite, gestionado con Poetry (`package-mode = false`).

## Comandos (siempre con `poetry run`, desde la raíz del repo)
- Instalar todo (incluye RAG): `poetry install --with rag`
- Crear la base con datos de prueba: `poetry run python scripts/crear_db.py` (`--reset` la recrea)
- Pruebas: `poetry run pytest -q` · Estilo: `poetry run ruff check .`
- Levantar la API: `poetry run uvicorn app.main:app --reload` → http://127.0.0.1:8000/docs
- Levantar la pantalla (con la API corriendo): `poetry run streamlit run ui/streamlit_app.py`
- Configurar los servidores MCP en el agente: `poetry run python scripts/configurar_mcp.py`
- Hook opcional de reindexado: `cp scripts/hooks/post-commit .git/hooks/ && chmod +x .git/hooks/post-commit`

## Arquitectura (monolito modular, ver docs/adr/ y docs/arquitectura.md)
- `app/`: API. `catalogo.py` (contexto catálogo), `pedidos.py` y `clientes.py` (contexto pedidos),
  `modelos.py` (contratos Pydantic), `db.py` (conexión), `main.py` (routers).
- `db/schema.sql`: esquema. `scripts/`: crear_db, probar_mcp, configurar_mcp. `ui/`: Streamlit.
- `mcp_servers/`: servidores MCP. `rag/`: índice y búsqueda semántica. `tests/`: pytest.
- `docs/adr/`: decisiones de arquitectura. `docs/bitacora.md`: evidencias del curso.

## Reglas
- Dependencias solo con `poetry add` (grupos `dev` y `rag`); nunca `pip install`.
- SQL siempre parametrizado (`?`); nunca f-strings con datos del usuario.
- Las reglas de negocio (precios, stock, estados) viven SOLO en la API; la pantalla y los
  servidores MCP la llaman por HTTP, nunca escriben en SQLite directamente.
- Cada endpoint nuevo lleva su prueba en `tests/`. Termina con ruff y pytest en verde.
- No leas `.env` ni `data/`; no subas secretos, `data/`, `logs/`, `.chroma/` ni la config MCP.
- MCP: SDK 2.x (`from mcp.server import MCPServer`). NO uses `mcp.server.fastmcp` (es la 1.x).
  En servidores stdio nunca uses `print()`: usa `logging` (stderr).

## Glosario
- Pedido: compra de un cliente con uno o más ítems; guarda el total del momento de la compra.
- Ítem: línea del pedido (`detalle_pedido`): producto, cantidad (1–20) y precio unitario histórico.
- Stock: unidades disponibles de un producto; nunca negativo. Al crear un pedido se descuenta.
- Cliente: persona con nombre y email único.
- Estado del pedido: `pendiente` → `pagado` → `entregado`; `pendiente`/`pagado` → `anulado`.
  Otra transición = 409. Al anular, el stock vuelve a los productos.

## Herramientas MCP
- cafe-archivos: lee archivos del proyecto (solo lectura, sin .env/.git/data). Tools:
  listar_archivos, leer_archivo, contar_lineas, buscar_texto; guardar_nota solo escribe en docs/notas/.
- cafe-db: consultas SELECT (máx. 50 filas), esquema en esquema://cafe,
  crear_pedido y anular_pedido vía API (requiere uvicorn). Todo queda en logs/auditoria.jsonl.
  Para "¿qué se vende más?" usa ventas_por_producto.
- cafe-contexto: buscar_codigo(consulta) busca por significado en código y docs.
  Úsalo ANTES de modificar algo que no sabes dónde está.
- Reindexar tras cambios: `poetry run python rag/indexar.py`
- Probar sin agente: `poetry run python scripts/probar_mcp.py mcp_servers/fs_server.py`
- Regenerar configuración: `poetry run python scripts/configurar_mcp.py`
