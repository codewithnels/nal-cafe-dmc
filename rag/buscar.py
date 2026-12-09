"""Búsqueda en el índice del proyecto: semántica (embeddings) e híbrida (semántica + palabras exactas).

Uso:  poetry run python rag/buscar.py "dónde se valida el stock"                 (híbrida)
      poetry run python rag/buscar.py --semantica "dónde se valida el stock"     (solo embeddings)
      poetry run python rag/buscar.py --tipo markdown "qué base de datos usamos"
"""
import math
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

import chromadb

RAIZ = Path(__file__).resolve().parent.parent
TIPOS = {"python", "markdown", "sql"}
CANDIDATOS = 20  # cuántos resultados de cada búsqueda se combinan en la híbrida
RRF_K = 60  # constante estándar de Reciprocal Rank Fusion
VACIAS = {  # palabras de 4+ letras que no ayudan a encontrar código
    "donde", "como", "cual", "cuales", "cuando", "para", "porque", "haya", "esta", "este", "estos",
    "esto", "usamos", "with", "where", "which", "when", "what", "does", "that", "this", "from",
    "have", "there", "they", "into", "sobre", "entre", "puede", "pueden", "hace",
}


def _coleccion():
    cliente = chromadb.PersistentClient(path=str(RAIZ / ".chroma"))
    try:
        return cliente.get_collection("codigo")
    except Exception as e:  # la colección no existe todavía
        raise RuntimeError("No hay índice. Ejecuta: poetry run python rag/indexar.py") from e


def _validar_tipo(tipo: str | None) -> dict | None:
    if tipo is not None and tipo not in TIPOS:
        raise ValueError(f"tipo debe ser uno de {sorted(TIPOS)}")
    return {"tipo": tipo} if tipo else None


def buscar(consulta: str, n: int = 3, tipo: str | None = None) -> list[dict]:
    """Top-n fragmentos más parecidos. tipo (opcional) filtra: python, markdown o sql (ejercicio 5.2)."""
    filtro = _validar_tipo(tipo)
    r = _coleccion().query(query_texts=[consulta], n_results=n, where=filtro)
    return [
        {**meta, "distancia": round(dist, 3), "fragmento": doc}
        for meta, dist, doc in zip(r["metadatas"][0], r["distances"][0], r["documents"][0], strict=True)
    ]


def _palabras(texto: str) -> list[str]:
    """Minúsculas, sin tildes, partiendo también identificadores (crear_pedido → crear, pedido)."""
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", plano)


def _bm25(consulta: list[str], documentos: list[list[str]]) -> list[float]:
    """Puntaje léxico BM25: premia palabras de la consulta raras en el índice."""
    n = len(documentos)
    promedio = sum(map(len, documentos)) / max(n, 1)
    df = Counter(p for doc in documentos for p in set(doc))
    puntajes = []
    for doc in documentos:
        tf = Counter(doc)
        s = 0.0
        for p in consulta:
            if tf[p]:
                idf = math.log(1 + (n - df[p] + 0.5) / (df[p] + 0.5))
                s += idf * tf[p] * 2.2 / (tf[p] + 1.2 * (0.25 + 0.75 * len(doc) / promedio))
        puntajes.append(s)
    return puntajes


def buscar_hibrido(consulta: str, n: int = 3, tipo: str | None = None) -> list[dict]:
    """Ejercicio 5.4: combina la búsqueda semántica con coincidencias exactas de palabras (4+ letras).

    Une ambos rankings con Reciprocal Rank Fusion: lo que aparece en los dos sube primero.
    """
    filtro = _validar_tipo(tipo)
    col = _coleccion()
    todos = col.get(where=filtro, include=["documents", "metadatas"])
    if not todos["ids"]:
        return []
    semanticos = buscar(consulta, n=min(CANDIDATOS, len(todos["ids"])), tipo=tipo)
    rango_sem = {f"{h['ruta']}:{h['inicio']}": i for i, h in enumerate(semanticos)}

    palabras = [p for p in dict.fromkeys(_palabras(consulta)) if len(p) >= 4 and p not in VACIAS]
    puntajes = _bm25(palabras, [_palabras(d) for d in todos["documents"]])
    lexicos = sorted((i for i, s in enumerate(puntajes) if s > 0), key=lambda i: -puntajes[i])[:CANDIDATOS]
    rango_lex = {todos["ids"][i]: r for r, i in enumerate(lexicos)}

    distancia = {f"{h['ruta']}:{h['inicio']}": h["distancia"] for h in semanticos}
    fusion = {
        id_: sum(1 / (RRF_K + rango[id_]) for rango in (rango_sem, rango_lex) if id_ in rango)
        for id_ in {*rango_sem, *rango_lex}
    }
    por_id = dict(zip(todos["ids"], zip(todos["metadatas"], todos["documents"], strict=True), strict=True))
    salida = []
    for id_ in sorted(fusion, key=lambda i: -fusion[i])[:n]:
        meta, doc = por_id[id_]
        salida.append({**meta, "distancia": distancia.get(id_), "puntaje": round(fusion[id_], 4),
                       "coincide": "ambas" if id_ in rango_sem and id_ in rango_lex
                       else ("semantica" if id_ in rango_sem else "exacta"),
                       "fragmento": doc})
    return salida


if __name__ == "__main__":
    argumentos = sys.argv[1:]
    tipo, funcion = None, buscar_hibrido
    while argumentos[:1] in (["--tipo"], ["--semantica"]):
        if argumentos[0] == "--semantica":
            funcion, argumentos = buscar, argumentos[1:]
        else:
            tipo, argumentos = argumentos[1], argumentos[2:]
    if not argumentos:
        sys.exit('Uso: poetry run python rag/buscar.py [--semantica] [--tipo python|markdown|sql] "pregunta"')
    for h in funcion(" ".join(argumentos), tipo=tipo):
        dist = f"{h['distancia']:.3f}" if h.get("distancia") is not None else "  -  "
        extra = f"  [{h['coincide']}]" if "coincide" in h else ""
        print(f"{dist}  {h['ruta']}:{h['inicio']}-{h['fin']}  ({h['nombre']}){extra}")
