"""Servidor MCP de ARCHIVOS: el agente puede listar y leer archivos del proyecto.

Seguridad (privilegio mínimo):
  - Solo dentro de la carpeta raíz del proyecto (bloquea ../ y rutas absolutas).
  - Nunca entrega secretos ni carpetas internas (.env, .git, .venv, data/).
  - Lectura con tamaño máximo. La única escritura (guardar_nota) solo puede crear
    notas en docs/notas/ con un nombre sin rutas.
IMPORTANTE: en un servidor stdio NO uses print(): stdout es el canal del protocolo.
"""
import logging
import os
import re
from pathlib import Path

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

RAIZ = Path(os.environ.get("FS_RAIZ", Path(__file__).resolve().parent.parent)).resolve()
BLOQUEADOS = {".env", ".git", ".venv", "data", ".chroma", "logs", "__pycache__"}
MAX_BYTES = 100_000
MAX_COINCIDENCIAS = 30
NOTAS = Path("docs") / "notas"
NOMBRE_NOTA = re.compile(r"^[a-z0-9-]{1,40}$")
MAX_NOTA = 5_000

SOLO_LECTURA = ToolAnnotations(read_only_hint=True)

logging.basicConfig(level=logging.INFO)  # los logs van a stderr, no a stdout
log = logging.getLogger("fs_server")

mcp = MCPServer("cafe-archivos", instructions="Lee archivos del proyecto CaféDMC (solo lectura).")


def _ruta_segura(relativa: str) -> Path:
    """Convierte una ruta relativa en absoluta y verifica que siga dentro de RAIZ."""
    destino = (RAIZ / relativa).resolve()
    if not destino.is_relative_to(RAIZ):
        raise ToolError(f"Acceso denegado: '{relativa}' está fuera del proyecto")
    if BLOQUEADOS & set(destino.relative_to(RAIZ).parts):
        raise ToolError(f"Acceso denegado: '{relativa}' es una carpeta o archivo protegido")
    return destino


@mcp.tool(annotations=SOLO_LECTURA)
def listar_archivos(carpeta: str = ".") -> list[str]:
    """Lista archivos y carpetas dentro de una carpeta del proyecto (ruta relativa)."""
    base = _ruta_segura(carpeta)
    if not base.is_dir():
        raise ToolError(f"'{carpeta}' no es una carpeta")
    log.info("listar_archivos %s", carpeta)
    return sorted(
        p.name + ("/" if p.is_dir() else "")
        for p in base.iterdir()
        if p.name not in BLOQUEADOS
    )


@mcp.tool(annotations=SOLO_LECTURA)
def leer_archivo(ruta: str) -> str:
    """Devuelve el contenido de un archivo de texto del proyecto (ruta relativa)."""
    archivo = _ruta_segura(ruta)
    if not archivo.is_file():
        raise ToolError(f"'{ruta}' no existe o no es un archivo")
    if archivo.stat().st_size > MAX_BYTES:
        raise ToolError(f"'{ruta}' supera {MAX_BYTES} bytes; pide una parte más pequeña")
    log.info("leer_archivo %s", ruta)
    return archivo.read_text(encoding="utf-8", errors="replace")


@mcp.tool(annotations=SOLO_LECTURA)
def contar_lineas(ruta: str) -> int:
    """Devuelve cuántas líneas tiene un archivo de texto del proyecto (ruta relativa)."""
    return len(leer_archivo(ruta).splitlines())


@mcp.tool(annotations=SOLO_LECTURA)
def buscar_texto(patron: str) -> list[str]:
    """Busca un texto exacto en los .py y .md del proyecto. Devuelve hasta 30 'ruta:línea: texto'."""
    if not patron.strip():
        raise ToolError("El patrón de búsqueda no puede estar vacío")
    resultados: list[str] = []
    for archivo in sorted(RAIZ.rglob("*")):
        relativa = archivo.relative_to(RAIZ)
        if BLOQUEADOS & set(relativa.parts) or archivo.suffix not in {".py", ".md"}:
            continue
        if not archivo.is_file() or archivo.stat().st_size > MAX_BYTES:
            continue
        texto = archivo.read_text(encoding="utf-8", errors="replace")
        for n, linea in enumerate(texto.splitlines(), start=1):
            if patron in linea:
                resultados.append(f"{relativa.as_posix()}:{n}: {linea.strip()}")
                if len(resultados) >= MAX_COINCIDENCIAS:  # no inundar el contexto del agente
                    log.info("buscar_texto %r (cortado en %d)", patron, MAX_COINCIDENCIAS)
                    return resultados
    log.info("buscar_texto %r (%d resultados)", patron, len(resultados))
    return resultados


@mcp.tool(annotations=ToolAnnotations(read_only_hint=False, destructive_hint=False, idempotent_hint=True))
def guardar_nota(nombre: str, texto: str) -> str:
    """Guarda una nota en docs/notas/<nombre>.md. Nombre: minúsculas, números y guiones (máx. 40)."""
    if not NOMBRE_NOTA.match(nombre):
        raise ToolError("Nombre inválido: usa solo minúsculas, números y guiones (máx. 40), sin rutas")
    if len(texto) > MAX_NOTA:
        raise ToolError(f"La nota supera {MAX_NOTA} caracteres")
    carpeta = RAIZ / NOTAS
    # Si docs/notas es un enlace simbólico podría apuntar fuera del proyecto o a data/
    if carpeta.is_symlink():
        raise ToolError("Acceso denegado: docs/notas no puede ser un enlace")
    destino = _ruta_segura(f"{NOTAS.as_posix()}/{nombre}.md")
    if destino.parent != carpeta.resolve():
        raise ToolError("Acceso denegado: las notas solo se guardan en docs/notas/")
    carpeta.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8")
    log.info("guardar_nota %s (%d caracteres)", nombre, len(texto))
    return f"Nota guardada en {destino.relative_to(RAIZ).as_posix()}"


@mcp.resource("adr://lista", mime_type="text/plain")
def lista_adr() -> str:
    """Nombres de las decisiones de arquitectura (ADR) del proyecto, una por línea."""
    return "\n".join(sorted(p.name for p in (RAIZ / "docs" / "adr").glob("*.md")))


if __name__ == "__main__":
    import sys

    if "--http" in sys.argv:  # modo remoto: http://127.0.0.1:8765/mcp
        mcp.run(transport="streamable-http", host="127.0.0.1", port=8765)
    else:
        mcp.run()  # modo local: stdio
