"""Mide el RAG: acierto@1 y acierto@3 con preguntas en español e inglés (ejercicio 5.1).

Acierto@k = preguntas cuyo archivo esperado aparece entre los k primeros resultados / total.
Compara la búsqueda solo semántica con la híbrida (ejercicio 5.4).
Uso:  poetry run python rag/evaluar.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from rag.buscar import buscar, buscar_hibrido  # noqa: E402

CASOS = [  # (pregunta, idioma, archivo esperado)
    ("¿Dónde se valida que haya stock suficiente al crear un pedido?", "es", "app/pedidos.py"),
    ("¿Cómo se bloquean las rutas fuera del proyecto?", "es", "mcp_servers/fs_server.py"),
    ("¿Qué base de datos usamos y por qué?", "es", "docs/adr/0001-stack.md"),
    ("Where is the order total calculated when creating an order?", "en", "app/pedidos.py"),
    ("How does the database server block write queries?", "en", "mcp_servers/db_server.py"),
    ("Which state transitions are allowed for an order?", "en", "app/pedidos.py"),
]
MODOS = {"semantica": buscar, "hibrida": buscar_hibrido}


def posicion(funcion, pregunta: str, esperado: str, k: int = 3) -> int | None:
    rutas = [r["ruta"] for r in funcion(pregunta, n=k)]
    return rutas.index(esperado) + 1 if esperado in rutas else None


def evaluar() -> dict[str, dict[str, tuple[float, float]]]:
    resultados: dict[str, dict[str, tuple[float, float]]] = {}
    print(f"{'idioma':<6} {'sem':<4} {'hib':<4} {'esperado':<26} pregunta")
    posiciones = {m: [] for m in MODOS}
    for pregunta, idioma, esperado in CASOS:
        fila = {m: posicion(f, pregunta, esperado) for m, f in MODOS.items()}
        for m, p in fila.items():
            posiciones[m].append((idioma, p))
        print(f"{idioma:<6} {fila['semantica'] or '-':<4} {fila['hibrida'] or '-':<4} {esperado:<26} {pregunta}")
    print()
    for modo, filas in posiciones.items():
        resultados[modo] = {}
        for grupo in ("es", "en", "todas"):
            sub = [p for i, p in filas if grupo in (i, "todas")]
            a1 = sum(p == 1 for p in sub) / len(sub)
            a3 = sum(p is not None for p in sub) / len(sub)
            resultados[modo][grupo] = (a1, a3)
            print(f"{modo:<10} {grupo:<6} acierto@1 = {a1:.2f}   acierto@3 = {a3:.2f}")
    return resultados


if __name__ == "__main__":
    evaluar()
