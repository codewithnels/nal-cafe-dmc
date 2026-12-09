# Demo de punta a punta con Claude Code (MCP + RAG)

Ejecutada el 2026-12-09 con `claude -p` (modo no interactivo) en la raíz del repo, con los 3 servidores
de `.mcp.json` y solo estas herramientas permitidas: las de `cafe-db`, `cafe-contexto`, lectura de
`cafe-archivos`, Read/Edit/Write y `poetry run pytest` / `poetry run ruff`. Transcripción generada desde
la salida `stream-json` del agente (llamadas a herramientas y resultados recortados).

## Prompt

```text
Demo del proyecto CaféDMC. Lee AGENTS.md y trabaja SOLO con lo que permite.

Parte A · Pregunta de negocio (usa SOLO el servidor cafe-db; lee primero el recurso esquema://cafe si lo necesitas):
1) ¿Cuáles son los 3 productos más vendidos en unidades y cuánto ingreso generó cada uno?
2) ¿Qué productos tienen menos de 25 unidades en stock?
Muestra el SQL o la herramienta que usaste en cada respuesta.

Parte B · Tarea: agrega el endpoint GET /productos/{producto_id}/disponible?cantidad=N que responda {"disponible": true/false, "stock": X}.
1) Usa buscar_codigo (servidor cafe-contexto) para encontrar dónde están el catálogo y las pruebas. Di qué archivos encontraste.
2) Usa cafe-db para ver qué productos tienen poco stock y elige uno para probar.
3) Implementa siguiendo AGENTS.md (SQL parametrizado, cantidad validada con Query(gt=0), 404 si el producto no existe, pruebas nuevas en tests/test_api.py incluyendo cantidad=0 → 422).
4) Ejecuta poetry run ruff check . y poetry run pytest -q y muéstrame el resultado.
No hagas commit. Al final resume en 5 viñetas qué herramientas MCP usaste y para qué.
```

## Traza de herramientas

Servidores MCP al iniciar: `cafe-archivos` (connected), `cafe-db` (connected), `cafe-contexto` (connected)

1. **ReadMcpResourceTool** `{"server": "cafe-db", "uri": "esquema://cafe"}`
   - resultado: `{"contents":[{"uri":"esquema://cafe","mimeType":"text/plain","text":"-- Esquema de CaféDMC (SQLite)\n-- Contexto \"catálogo\": categorias, productos\n-- Contexto \"pedidos\":  clientes, pedidos, detalle_pedido\nPRAGMA fo`
2. **mcp__cafe-db__ventas_por_producto** `{}`
   - resultado: `{"result":[{"nombre":"Espresso","unidades":3,"ingresos":21},{"nombre":"Capuchino","unidades":2,"ingresos":21},{"nombre":"Croissant","unidades":2,"ingresos":13},{"nombre":"Torta de chocolate","unidades":1,"ingresos":12},{`
3. **mcp__cafe-contexto__buscar_codigo** `{"consulta": "endpoint de productos del catálogo con stock", "tipo": "python"}`
   - resultado: `{"result":[{"tipo":"python","fin":106,"inicio":101,"nombre":"test_anular_devuelve_stock","ruta":"tests/test_api.py","distancia":0.662,"puntaje":0.0323,"coincide":"ambas","fragmento":"# tests/test_api.py · test_anular_dev`
4. **mcp__cafe-contexto__buscar_codigo** `{"consulta": "pruebas de la API con TestClient para productos", "tipo": "python"}`
   - resultado: `{"result":[{"tipo":"python","nombre":"test_listar_productos","inicio":9,"fin":12,"ruta":"tests/test_api.py","distancia":0.438,"puntaje":0.0323,"coincide":"ambas","fragmento":"# tests/test_api.py · test_listar_productos\n`
5. **mcp__cafe-db__consulta_sql** `{"sql": "SELECT p.id, p.nombre, p.stock, p.activo FROM productos p WHERE p.stock < 25 ORDER BY p.stock"}`
   - resultado: `{"result":[{"id":8,"nombre":"Torta de chocolate","stock":20,"activo":1}]}`
6. **mcp__cafe-db__consulta_sql** `{"sql": "SELECT pr.nombre, SUM(d.cantidad) AS unidades, ROUND(SUM(d.cantidad * d.precio_unitario), 2) AS ingresos FROM detalle_pedido d JOIN pedidos pe ON pe.id = d.pedido_id JOIN productos pr ON pr.id = d.producto_id WHERE pe.estado <> 'anulado' GROUP BY pr.id ORDER BY unidades DESC, ingresos DESC `
   - resultado: `{"result":[{"nombre":"Espresso","unidades":3,"ingresos":21},{"nombre":"Capuchino","unidades":2,"ingresos":21},{"nombre":"Croissant","unidades":2,"ingresos":13}]}`
7. **Read** `app/catalogo.py`
   - resultado: `1	"""Contexto CATÁLOGO: productos y categorías. Solo lee sus propias tablas.""" 2	from fastapi import APIRouter, HTTPException 3	 4	from app.db import Conexion 5	from app.modelos import Producto 6	 7	router = APIRouter(p`
8. **Read** `tests/test_api.py`
   - resultado: `1	"""Pruebas de la API. Usan una base temporal para no tocar data/cafe.db (ver conftest.py).""" 2	import pytest 3	 4	 5	def test_salud(cliente): 6	    assert cliente.get("/salud").json() == {"estado": "ok"} 7	 8	 9	def t`
9. **Read** `app/modelos.py`
   - resultado: `1	"""Contratos (Pydantic) de la API. Son la 'especificación' que lee el agente.""" 2	from typing import Literal 3	 4	from pydantic import BaseModel, Field 5	 6	EstadoPedido = Literal["pendiente", "pagado", "entregado", "`
10. **Edit** `{"file_path": "app/modelos.py"} (ver diff en git)`
   - resultado: `The file /Users/nalarcon/Downloads/curso/nal-cafe-dmc/app/modelos.py has been updated successfully. (file state is current in your context — no need to Read it back)`
11. **Edit** `{"file_path": "app/catalogo.py"} (ver diff en git)`
   - resultado: `The file /Users/nalarcon/Downloads/curso/nal-cafe-dmc/app/catalogo.py has been updated successfully. (file state is current in your context — no need to Read it back)`
12. **Edit** `{"file_path": "app/catalogo.py"} (ver diff en git)`
   - resultado: `The file /Users/nalarcon/Downloads/curso/nal-cafe-dmc/app/catalogo.py has been updated successfully. (file state is current in your context — no need to Read it back)`
13. **Edit** `{"file_path": "tests/test_api.py"} (ver diff en git)`
   - resultado: `The file /Users/nalarcon/Downloads/curso/nal-cafe-dmc/tests/test_api.py has been updated successfully. (file state is current in your context — no need to Read it back)`
14. **Bash** `{"command": "poetry run ruff check . && poetry run pytest -q", "description": "Run linter and test suite"}`
   - resultado: `All checks passed! ........................................................................ [ 92%] ......                                                                   [100%] 78 passed in 4.16s`

Turnos: 16 · duración: 48 s

## Respuesta final del agente

Terminé las dos partes. Usé solo lo que permite AGENTS.md y no hice commit.

## Parte A · Preguntas de negocio (servidor cafe-db)

Primero leí el recurso `esquema://cafe` para ver las tablas `productos`, `pedidos` y `detalle_pedido`.

**1) Los 3 productos más vendidos en unidades**

Herramienta: `ventas_por_producto`, que excluye los pedidos anulados. Lo comprobé también con `consulta_sql` y salió lo mismo:
```sql
SELECT pr.nombre, SUM(d.cantidad) AS unidades,
       ROUND(SUM(d.cantidad * d.precio_unitario), 2) AS ingresos
FROM detalle_pedido d
JOIN pedidos pe   ON pe.id = d.pedido_id
JOIN productos pr ON pr.id = d.producto_id
WHERE pe.estado <> 'anulado'
GROUP BY pr.id ORDER BY unidades DESC, ingresos DESC LIMIT 3
```
| # | Producto | Unidades | Ingresos |
|---|---|---|---|
| 1 | Espresso | 3 | S/ 21 |
| 2 | Capuchino | 2 | S/ 21 |
| 3 | Croissant | 2 | S/ 13 |

Capuchino y Croissant empatan en unidades; los desempaté por ingresos. El resto de productos vendió 1 unidad, así que el top 3 queda claro. Ojo: hay muy pocos pedidos en la base, así que la muestra es pequeña.

**2) Productos con menos de 25 unidades en stock**

Herramienta: `consulta_sql`:
```sql
SELECT p.id, p.nombre, p.stock, p.activo FROM productos p WHERE p.stock < 25 ORDER BY p.stock
```
Solo hay uno: **Torta de chocolate** (id 8), con **20 unidades**.

## Parte B · Endpoint `GET /productos/{producto_id}/disponible?cantidad=N`

**1) Lo que encontró `buscar_codigo`:**
- `app/catalogo.py`: el router `/productos`, con `listar_productos`, `obtener_producto` y la consulta base `SQL_BASE`.
- `app/modelos.py`: el contrato `Producto`.
- `tests/test_api.py`: las pruebas de productos, de stock y de anulación.

**2) Producto para probar:** la Torta de chocolate (id 8, stock 20). También es el producto que las pruebas existentes usan para casos de stock.

**3) Cambios:**
- **`app/modelos.py`**: nuevo contrato `Disponibilidad` con `disponible: bool` y `stock: int`.
- **`app/catalogo.py`**: nuevo endpoint `producto_disponible`.
  - La consulta va parametrizada: `SELECT stock FROM productos WHERE id = ? AND activo = 1`.
  - `cantidad` se valida con `Annotated[int, Query(gt=0)]`.
  - Si el producto no existe o está inactivo, responde 404, igual que `GET /productos/{id}`.
  - Solo consulta el stock, no lo reserva.
- **`tests/test_api.py`**: 10 casos nuevos.
  - Con cantidad 1, 20 y 21 responde true, true y false, con `stock: 20`.
  - Tras un pedido de 15, pedir 6 da `{"disponible": false, "stock": 5}`.
  - Un producto inexistente da 404.
  - `cantidad=0`, `-3`, `"x"` o sin `cantidad` dan **422**.

**4) Resultado de ruff y pytest:**
```
$ poetry run ruff check .
All checks passed!
$ poetry run pytest -q
........................................................................ [ 92%]
......                                                                   [100%]
78 passed in 4.16s
```

El índice de búsqueda todavía no incluye el endpoint nuevo. Para que `buscar_codigo` lo encuentre hay que ejecutar `poetry run python rag/indexar.py`.

## Herramientas MCP usadas
- **`esquema://cafe`** (recurso de cafe-db): leer el esquema y las columnas reales antes de escribir SQL.
- **`ventas_por_producto`** (cafe-db): responder qué se vende más, que es lo que AGENTS.md indica para esa pregunta.
- **`consulta_sql`** (cafe-db): comprobar el top 3 con SQL propio y listar los productos con stock menor a 25, que también usé para elegir el producto de prueba.
- **`buscar_codigo`** (cafe-contexto, 2 búsquedas): localizar el catálogo (`app/catalogo.py`, `app/modelos.py`) y las pruebas (`tests/test_api.py`) antes de modificarlos.
- **Ninguna herramienta de escritura**: no usé `crear_pedido` ni `anular_pedido`, así que la base real quedó intacta. Las pruebas corren sobre una base temporal (ver `conftest.py`), y las consultas quedaron registradas en `logs/auditoria.jsonl`.
