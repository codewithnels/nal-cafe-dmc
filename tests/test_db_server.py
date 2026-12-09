"""Pruebas del servidor MCP de base de datos con el cliente MCP en memoria (ejercicio 4.5).

Client(db_server.mcp) conecta en el mismo proceso, sin subprocesos ni agente.
"""
import json

import pytest
from fastapi.testclient import TestClient
from mcp import Client

from app.main import app
from mcp_servers import db_server

pytestmark = pytest.mark.anyio


@pytest.fixture()
def servidor(db_temporal, tmp_path, monkeypatch):
    """db_server apuntando a la base temporal y con auditoría en una carpeta temporal."""
    monkeypatch.setattr(db_server, "DB", db_temporal)
    monkeypatch.setattr(db_server, "AUDITORIA", tmp_path / "logs" / "auditoria.jsonl")
    return db_server


@pytest.fixture()
def api_en_memoria(servidor, monkeypatch):
    """Las herramientas de escritura llaman a la API real, pero en memoria (TestClient)."""
    api = TestClient(app)
    monkeypatch.setattr(servidor.httpx, "post", lambda url, json, timeout: api.post(url, json=json))
    monkeypatch.setattr(servidor.httpx, "patch", lambda url, json, timeout: api.patch(url, json=json))
    return api


async def _llamar(herramienta: str, **argumentos):
    async with Client(db_server.mcp) as cliente:
        return await cliente.call_tool(herramienta, argumentos)


def _texto(resultado) -> str:
    return " ".join(getattr(b, "text", "") for b in resultado.content)


def _json(resultado) -> dict:
    return json.loads(_texto(resultado))


def _auditoria(servidor) -> list[dict]:
    return [json.loads(linea) for linea in servidor.AUDITORIA.read_text(encoding="utf-8").splitlines()]


async def test_herramientas_publicadas(servidor):
    async with Client(db_server.mcp) as cliente:
        nombres = {h.name for h in (await cliente.list_tools()).tools}
    assert nombres == {"listar_tablas", "describir_tabla", "consulta_sql", "ventas_por_producto",
                       "crear_pedido", "anular_pedido"}


async def test_lista_de_tablas(servidor):
    r = await _llamar("listar_tablas")
    assert not r.is_error
    assert set(r.structured_content["result"]) == {"categorias", "productos", "clientes",
                                                    "pedidos", "detalle_pedido"}


async def test_consulta_valida(servidor):
    r = await _llamar("consulta_sql", sql="SELECT nombre, stock FROM productos")
    assert not r.is_error
    assert len(r.structured_content["result"]) == 8


@pytest.mark.parametrize(("sql", "mensaje"), [
    ("DROP TABLE productos", "Solo se permiten consultas SELECT"),
    ("SELECT 1; DROP TABLE productos", "Solo se permite una sentencia por consulta"),
    ("WITH x AS (SELECT 1) DELETE FROM productos", "not authorized"),
    ("SELECT * FROM pragma_table_info('productos') UNION SELECT 1,2,3,4,5,6", None),
    ("WITH RECURSIVE n(x) AS (SELECT 1 UNION ALL SELECT x+1 FROM n) SELECT count(*) FROM n",
     "not authorized"),
])
async def test_ataques_bloqueados(servidor, sql, mensaje):
    r = await _llamar("consulta_sql", sql=sql)
    assert r.is_error
    if mensaje:
        assert mensaje in _texto(r)
    assert _auditoria(servidor)[-1]["resultado"].startswith(("bloqueado", "error"))


async def test_la_base_sigue_intacta(servidor):
    await _llamar("consulta_sql", sql="WITH x AS (SELECT 1) DELETE FROM productos")
    r = await _llamar("consulta_sql", sql="SELECT count(*) AS n FROM productos")
    assert r.structured_content["result"] == [{"n": 8}]


async def test_maximo_50_filas(servidor):
    sql = "SELECT a.id FROM productos a, productos b"  # 64 combinaciones
    r = await _llamar("consulta_sql", sql=sql)
    assert len(r.structured_content["result"]) == db_server.MAX_FILAS


async def test_emails_enmascarados(servidor):
    r = await _llamar("consulta_sql", sql="SELECT nombre, email FROM clientes ORDER BY id")
    emails = [f["email"] for f in r.structured_content["result"]]
    assert emails == ["a***@ejemplo.com", "l***@ejemplo.com", "m***@ejemplo.com"]


def test_enmascarar_solo_emails():
    assert db_server._enmascarar("ana@ejemplo.com") == "a***@ejemplo.com"
    assert db_server._enmascarar("Ana Torres") == "Ana Torres"
    assert db_server._enmascarar(12) == 12


async def test_consulta_lenta_se_interrumpe(servidor):
    # Ejercicio 4.6: 10 copias de la tabla = 8**10 combinaciones; se corta a los 2 segundos
    tablas = ", ".join(f"productos t{i}" for i in range(10))
    r = await _llamar("consulta_sql", sql=f"SELECT count(*) FROM {tablas}")
    assert r.is_error
    assert "interrupted" in _texto(r)


async def test_ventas_por_producto(servidor):
    r = await _llamar("ventas_por_producto")
    filas = r.structured_content["result"]
    assert filas[0] == {"nombre": "Espresso", "unidades": 3, "ingresos": 21.0}
    assert [f["unidades"] for f in filas] == sorted((f["unidades"] for f in filas), reverse=True)


async def test_crear_pedido_via_api(api_en_memoria, servidor):
    r = await _llamar("crear_pedido", cliente_id=1, producto_id=2, cantidad=1)
    assert not r.is_error
    assert _json(r)["total"] == 8.0
    r = await _llamar("crear_pedido", cliente_id=1, producto_id=2, cantidad=500)
    assert r.is_error
    assert "422" in _texto(r)


async def test_anular_pedido_via_api(api_en_memoria, servidor):
    r = await _llamar("anular_pedido", pedido_id=3, motivo="El cliente se arrepintió")
    assert not r.is_error
    assert _json(r)["estado"] == "anulado"
    assert _auditoria(servidor)[-1]["entrada"]["motivo"] == "El cliente se arrepintió"


async def test_anular_pedido_exige_motivo(api_en_memoria, servidor):
    r = await _llamar("anular_pedido", pedido_id=3, motivo="porque")
    assert r.is_error
    assert "mínimo" in _texto(r)


async def test_anular_pedido_entregado_es_409(api_en_memoria, servidor):
    r = await _llamar("anular_pedido", pedido_id=1, motivo="Intento anular uno entregado")
    assert r.is_error
    assert "409" in _texto(r)


async def test_resource_y_prompt(servidor):
    async with Client(db_server.mcp) as cliente:
        esquema = await cliente.read_resource("esquema://cafe")
        prompt = await cliente.get_prompt("analizar_ventas", {"enfoque": "clientes"})
    assert "CREATE TABLE IF NOT EXISTS pedidos" in esquema.contents[0].text
    assert "clientes" in prompt.messages[0].content.text
