"""Pruebas del RAG que no necesitan el modelo de embeddings (fragmentación y ranking léxico).

Si chromadb no está instalado (poetry install sin --with rag), se omiten.
"""
import pytest

pytest.importorskip("chromadb")

from rag import buscar, indexar  # noqa: E402


def test_python_un_fragmento_por_funcion():
    nombres = [f["nombre"] for f in indexar.fragmentos_python(indexar.RAIZ / "app" / "pedidos.py")]
    assert nombres == ["crear_pedido", "obtener_pedido", "cambiar_estado"]


def test_markdown_por_seccion():
    nombres = [f["nombre"] for f in indexar.fragmentos_markdown(indexar.RAIZ / "docs" / "adr" / "0001-stack.md")]
    assert nombres[:3] == ["ADR-0001: Stack tecnológico", "Contexto", "Decisión"]


def test_sql_un_fragmento_por_tabla():
    fragmentos = indexar.fragmentos_sql(indexar.RAIZ / "db" / "schema.sql")
    assert [f["nombre"] for f in fragmentos] == ["categorias", "productos", "clientes", "pedidos",
                                                  "detalle_pedido"]
    assert all(f["texto"].rstrip().endswith(");") for f in fragmentos)


def test_recorrer_no_indexa_carpetas_ignoradas():
    rutas = {f["ruta"] for f in indexar.recorrer()}
    assert "app/pedidos.py" in rutas and "db/schema.sql" in rutas
    assert not any(r.startswith((".venv/", "data/", "logs/", ".chroma/")) for r in rutas)


def test_palabras_sin_tildes_y_por_identificador():
    assert buscar._palabras("Validación de crear_pedido") == ["validacion", "de", "crear", "pedido"]


def test_bm25_premia_coincidencias():
    docs = [["stock", "pedido"], ["precio"], ["stock", "stock", "insuficiente"]]
    puntajes = buscar._bm25(["stock"], docs)
    assert puntajes[1] == 0 and puntajes[0] > 0 and puntajes[2] > 0


def test_tipo_invalido():
    with pytest.raises(ValueError):
        buscar.buscar("algo", tipo="java")
