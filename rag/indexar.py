"""Indexa el código y la documentación del proyecto en Chroma (RAG para código).

Estrategia de fragmentación (chunking):
  - .py  → un fragmento por función o clase de primer nivel (usando ast).
  - .md  → un fragmento por sección (cada encabezado #, ##, ###).
  - .sql → un fragmento por cada CREATE TABLE (ejercicio 5.3).
Cada fragmento guarda metadatos: ruta, tipo, nombre y líneas, para citar la fuente.

Uso:  poetry run python rag/indexar.py
"""
import ast
import re
import sys
from pathlib import Path

import chromadb

RAIZ = Path(__file__).resolve().parent.parent
IGNORAR = {".venv", ".git", "data", ".chroma", "logs", "__pycache__", ".pytest_cache", ".ruff_cache"}
COLECCION = "codigo"
CREATE_TABLE = re.compile(r"CREATE TABLE(?: IF NOT EXISTS)?\s+(\w+)", re.IGNORECASE)


def fragmentos_python(ruta: Path) -> list[dict]:
    texto = ruta.read_text(encoding="utf-8")
    lineas = texto.splitlines()
    try:
        arbol = ast.parse(texto)
    except SyntaxError:
        return []
    salida = []
    for nodo in arbol.body:
        if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            inicio = (nodo.decorator_list[0].lineno if nodo.decorator_list else nodo.lineno)
            codigo = "\n".join(lineas[inicio - 1 : nodo.end_lineno])
            salida.append({"texto": codigo, "nombre": nodo.name, "tipo": "python",
                           "inicio": inicio, "fin": nodo.end_lineno})
    if not salida and texto.strip():  # archivo sin funciones: se indexa completo
        salida.append({"texto": texto, "nombre": ruta.stem, "tipo": "python",
                       "inicio": 1, "fin": len(lineas)})
    return salida


def fragmentos_markdown(ruta: Path) -> list[dict]:
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    cortes = [i for i, linea in enumerate(lineas) if re.match(r"^#{1,3} ", linea)] or [0]
    if cortes[0] != 0:
        cortes.insert(0, 0)
    salida = []
    for a, b in zip(cortes, cortes[1:] + [len(lineas)], strict=True):
        bloque = "\n".join(lineas[a:b]).strip()
        if bloque:
            titulo = lineas[a].lstrip("# ").strip() or ruta.stem
            salida.append({"texto": bloque, "nombre": titulo, "tipo": "markdown",
                           "inicio": a + 1, "fin": b})
    return salida


def fragmentos_sql(ruta: Path) -> list[dict]:
    """Un fragmento por CREATE TABLE, desde esa línea hasta el ');' que la cierra."""
    lineas = ruta.read_text(encoding="utf-8").splitlines()
    salida = []
    for i, linea in enumerate(lineas):
        m = CREATE_TABLE.search(linea)
        if not m:
            continue
        fin = next((j for j in range(i, len(lineas)) if lineas[j].strip().endswith(");")), len(lineas) - 1)
        salida.append({"texto": "\n".join(lineas[i : fin + 1]), "nombre": m.group(1), "tipo": "sql",
                       "inicio": i + 1, "fin": fin + 1})
    return salida


FRAGMENTADORES = {".py": fragmentos_python, ".md": fragmentos_markdown, ".sql": fragmentos_sql}


def recorrer() -> list[dict]:
    todos = []
    for ruta in sorted(RAIZ.rglob("*")):
        if IGNORAR & set(ruta.relative_to(RAIZ).parts) or not ruta.is_file():
            continue
        fragmentar = FRAGMENTADORES.get(ruta.suffix)
        if fragmentar is None:
            continue
        partes = fragmentar(ruta)
        for p in partes:
            p["ruta"] = ruta.relative_to(RAIZ).as_posix()
        todos.extend(partes)
    return todos


def indexar() -> int:
    fragmentos = recorrer()
    assert fragmentos, "No se encontraron archivos .py, .md ni .sql para indexar"
    cliente = chromadb.PersistentClient(path=str(RAIZ / ".chroma"))
    # Reindexado completo: borra y vuelve a crear (simple y sin fragmentos huérfanos)
    if COLECCION in [c.name for c in cliente.list_collections()]:
        cliente.delete_collection(COLECCION)
    col = cliente.create_collection(COLECCION, metadata={"hnsw:space": "cosine"})
    col.add(
        ids=[f"{f['ruta']}:{f['inicio']}" for f in fragmentos],
        documents=[f"# {f['ruta']} · {f['nombre']}\n{f['texto']}" for f in fragmentos],
        metadatas=[{k: f[k] for k in ("ruta", "nombre", "tipo", "inicio", "fin")} for f in fragmentos],
    )
    return len(fragmentos)


if __name__ == "__main__":
    n = indexar()
    print(f"✅ {n} fragmentos indexados en .chroma/ (colección '{COLECCION}')", file=sys.stderr)
