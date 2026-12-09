"""Contexto PEDIDOS (clientes): consulta de clientes y su historial (ejercicios 2.1 y 2.4)."""
from fastapi import APIRouter, HTTPException

from app.db import Conexion
from app.modelos import Cliente, PedidoHistorial

router = APIRouter(prefix="/clientes", tags=["clientes"])


def _existe_cliente(con, cliente_id: int) -> dict:
    fila = con.execute("SELECT id, nombre, email FROM clientes WHERE id = ?", (cliente_id,)).fetchone()
    if fila is None:
        raise HTTPException(status_code=404, detail="Cliente no encontrado")
    return dict(fila)


@router.get("/{cliente_id}", response_model=Cliente)
def obtener_cliente(cliente_id: int, con: Conexion):
    return _existe_cliente(con, cliente_id)


@router.get("/{cliente_id}/pedidos", response_model=list[PedidoHistorial])
def pedidos_de_cliente(cliente_id: int, con: Conexion):
    """Historial de pedidos de un cliente, del más reciente al más antiguo."""
    _existe_cliente(con, cliente_id)
    filas = con.execute(
        "SELECT id, cliente_id, estado, total, fecha FROM pedidos WHERE cliente_id = ?"
        " ORDER BY id DESC", (cliente_id,)).fetchall()
    return [dict(f) for f in filas]
