"""Pruebas de la API. Usan una base temporal para no tocar data/cafe.db (ver conftest.py)."""
import pytest


def test_salud(cliente):
    assert cliente.get("/salud").json() == {"estado": "ok"}


def test_listar_productos(cliente):
    r = cliente.get("/productos")
    assert r.status_code == 200
    assert len(r.json()) == 8


def test_filtrar_por_categoria(cliente):
    r = cliente.get("/productos", params={"categoria": "Pastelería"})
    assert {p["nombre"] for p in r.json()} == {"Croissant", "Torta de chocolate"}


def test_producto_inexistente(cliente):
    assert cliente.get("/productos/999").status_code == 404


def test_crear_pedido_calcula_total(cliente):
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 1, "cantidad": 2}, {"producto_id": 7, "cantidad": 1}]})
    assert r.status_code == 201
    assert r.json()["total"] == 20.5  # 2 x 7.0 + 1 x 6.5


def test_stock_insuficiente(cliente):
    # La torta (id 8) tiene 20 unidades en stock: 2 pedidos de 15 superan el stock
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 8, "cantidad": 15}]})
    assert r.status_code == 201
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 8, "cantidad": 15}]})
    assert r.status_code == 409


def test_cantidad_maxima(cliente):
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [{"producto_id": 1, "cantidad": 21}]})
    assert r.status_code == 422


# --- Ejercicio 2.1: consultar un cliente -------------------------------------------------

def test_obtener_cliente(cliente):
    r = cliente.get("/clientes/1")
    assert r.status_code == 200
    assert r.json() == {"id": 1, "nombre": "Ana Torres", "email": "ana@ejemplo.com"}


def test_cliente_inexistente(cliente):
    assert cliente.get("/clientes/999").status_code == 404


# --- Ejercicio 2.3: cambio de estado con reglas -------------------------------------------

def _nuevo_pedido(cliente, producto_id=8, cantidad=5) -> int:
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": producto_id, "cantidad": cantidad}]})
    assert r.status_code == 201
    return r.json()["id"]


@pytest.mark.parametrize("camino", [
    ["pagado"], ["pagado", "entregado"], ["anulado"], ["pagado", "anulado"],
])
def test_transiciones_permitidas(cliente, camino):
    pid = _nuevo_pedido(cliente)
    for estado in camino:
        r = cliente.patch(f"/pedidos/{pid}/estado", json={"estado": estado})
        assert r.status_code == 200, r.json()
        assert r.json()["estado"] == estado


@pytest.mark.parametrize("camino", [
    ["entregado"],                       # pendiente → entregado
    ["pagado", "pendiente"],             # no se vuelve atrás
    ["pagado", "entregado", "anulado"],  # entregado es final
    ["anulado", "pagado"],               # anulado es final
])
def test_transiciones_prohibidas(cliente, camino):
    pid = _nuevo_pedido(cliente)
    for estado in camino[:-1]:
        assert cliente.patch(f"/pedidos/{pid}/estado", json={"estado": estado}).status_code == 200
    r = cliente.patch(f"/pedidos/{pid}/estado", json={"estado": camino[-1]})
    assert r.status_code == 409


def test_estado_invalido_es_422(cliente):
    pid = _nuevo_pedido(cliente)
    assert cliente.patch(f"/pedidos/{pid}/estado", json={"estado": "regalado"}).status_code == 422


def test_cambiar_estado_pedido_inexistente(cliente):
    assert cliente.patch("/pedidos/999/estado", json={"estado": "pagado"}).status_code == 404


def test_anular_devuelve_stock(cliente):
    stock_inicial = cliente.get("/productos/8").json()["stock"]
    pid = _nuevo_pedido(cliente, producto_id=8, cantidad=5)
    assert cliente.get("/productos/8").json()["stock"] == stock_inicial - 5
    cliente.patch(f"/pedidos/{pid}/estado", json={"estado": "anulado"})
    assert cliente.get("/productos/8").json()["stock"] == stock_inicial


# --- Ejercicio 2.4: historial de pedidos --------------------------------------------------

def test_historial_de_cliente(cliente):
    r = cliente.get("/clientes/1/pedidos")
    assert r.status_code == 200
    assert [p["estado"] for p in r.json()] == ["entregado", "entregado"]  # Ana tiene 2 pedidos
    assert all("fecha" in p for p in r.json())


def test_historial_cliente_inexistente(cliente):
    assert cliente.get("/clientes/999/pedidos").status_code == 404


# --- Disponibilidad de un producto ---------------------------------------------------------
# La torta (id 8) tiene 20 unidades: es el producto con menos stock según cafe-db.

@pytest.mark.parametrize("cantidad, esperado", [(1, True), (20, True), (21, False)])
def test_disponible_segun_stock(cliente, cantidad, esperado):
    r = cliente.get("/productos/8/disponible", params={"cantidad": cantidad})
    assert r.status_code == 200
    assert r.json() == {"disponible": esperado, "stock": 20}


def test_disponible_refleja_pedidos(cliente):
    _nuevo_pedido(cliente, producto_id=8, cantidad=15)
    r = cliente.get("/productos/8/disponible", params={"cantidad": 6})
    assert r.json() == {"disponible": False, "stock": 5}


def test_disponible_producto_inexistente(cliente):
    assert cliente.get("/productos/999/disponible", params={"cantidad": 1}).status_code == 404


@pytest.mark.parametrize("params", [{"cantidad": 0}, {"cantidad": -3}, {"cantidad": "x"}, {}])
def test_disponible_cantidad_invalida_es_422(cliente, params):
    assert cliente.get("/productos/8/disponible", params=params).status_code == 422


# --- Regresión: dos líneas del mismo producto que juntas superan el stock -----------------
# Antes devolvía 500 (el CHECK stock >= 0 de la base frenaba el UPDATE). Debe ser 409 y no tocar nada.

def test_lineas_repetidas_que_superan_stock_son_409(cliente):
    r = cliente.post("/pedidos", json={"cliente_id": 1, "items": [
        {"producto_id": 8, "cantidad": 15}, {"producto_id": 8, "cantidad": 15}]})
    assert r.status_code == 409
    assert cliente.get("/productos/8").json()["stock"] == 20  # la transacción no dejó nada a medias
    assert len(cliente.get("/clientes/1/pedidos").json()) == 2  # no se creó un pedido nuevo
