"""Contexto PEDIDOS: crea pedidos validando stock y calculando el total."""
import sqlite3

from fastapi import APIRouter, HTTPException

from app.db import Conexion
from app.modelos import CambioEstado, Pedido, PedidoNuevo

router = APIRouter(prefix="/pedidos", tags=["pedidos"])

# Ejercicio 2.3: transiciones permitidas del estado de un pedido. Cualquier otra → 409.
TRANSICIONES: dict[str, set[str]] = {
    "pendiente": {"pagado", "anulado"},
    "pagado": {"entregado", "anulado"},
    "entregado": set(),
    "anulado": set(),
}


@router.post("", response_model=Pedido, status_code=201)
def crear_pedido(datos: PedidoNuevo, con: Conexion):
    if con.execute("SELECT 1 FROM clientes WHERE id = ?", (datos.cliente_id,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    total = 0.0
    lineas = []
    pedido_por_producto: dict[int, int] = {}  # varias líneas del mismo producto suman contra su stock
    for item in datos.items:
        prod = con.execute(
            "SELECT id, precio, stock FROM productos WHERE id = ? AND activo = 1",
            (item.producto_id,),
        ).fetchone()
        if prod is None:
            raise HTTPException(status_code=404, detail=f"Producto {item.producto_id} no existe")
        pedido_por_producto[item.producto_id] = pedido_por_producto.get(item.producto_id, 0) + item.cantidad
        if prod["stock"] < pedido_por_producto[item.producto_id]:
            raise HTTPException(status_code=409, detail=f"Stock insuficiente para producto {item.producto_id}")
        total += prod["precio"] * item.cantidad
        lineas.append((item.producto_id, item.cantidad, prod["precio"]))
    try:
        with con:  # transacción: todo o nada
            cur = con.execute("INSERT INTO pedidos(cliente_id, total) VALUES (?, ?)",
                              (datos.cliente_id, round(total, 2)))
            pedido_id = cur.lastrowid
            for producto_id, cantidad, precio in lineas:
                con.execute(
                    "INSERT INTO detalle_pedido(pedido_id, producto_id, cantidad, precio_unitario)"
                    " VALUES (?,?,?,?)", (pedido_id, producto_id, cantidad, precio))
                con.execute("UPDATE productos SET stock = stock - ? WHERE id = ?", (cantidad, producto_id))
    except sqlite3.IntegrityError as e:
        # Última barrera: si otro pedido simultáneo consumió el stock, el CHECK (stock >= 0)
        # revierte la transacción; respondemos 409 en lugar de un 500.
        raise HTTPException(status_code=409, detail="Stock insuficiente (cambió durante el pedido)") from e
    return {"id": pedido_id, "cliente_id": datos.cliente_id, "estado": "pendiente",
            "total": round(total, 2)}


@router.get("/{pedido_id}", response_model=Pedido)
def obtener_pedido(pedido_id: int, con: Conexion):
    fila = con.execute("SELECT id, cliente_id, estado, total FROM pedidos WHERE id = ?",
                       (pedido_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    return dict(fila)


@router.patch("/{pedido_id}/estado", response_model=Pedido)
def cambiar_estado(pedido_id: int, cambio: CambioEstado, con: Conexion):
    """Cambia el estado según TRANSICIONES. Al anular, devuelve el stock de sus productos."""
    fila = con.execute("SELECT id, cliente_id, estado, total FROM pedidos WHERE id = ?",
                       (pedido_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Pedido no encontrado")
    actual = fila["estado"]
    if cambio.estado not in TRANSICIONES[actual]:
        raise HTTPException(status_code=409,
                            detail=f"Transición no permitida: {actual} → {cambio.estado}")
    with con:  # transacción: estado y stock cambian juntos o no cambian
        con.execute("UPDATE pedidos SET estado = ? WHERE id = ?", (cambio.estado, pedido_id))
        if cambio.estado == "anulado":
            con.execute(
                "UPDATE productos SET stock = stock + ("
                " SELECT SUM(d.cantidad) FROM detalle_pedido d"
                " WHERE d.pedido_id = ? AND d.producto_id = productos.id)"
                " WHERE id IN (SELECT producto_id FROM detalle_pedido WHERE pedido_id = ?)",
                (pedido_id, pedido_id))
    return {**dict(fila), "estado": cambio.estado}
