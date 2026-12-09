"""Servidor MCP de CONTEXTO: búsqueda semántica en el código y la documentación."""
import logging
import sys
from pathlib import Path
from typing import Literal

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # para importar rag/
from rag.buscar import buscar, buscar_hibrido  # noqa: E402

logging.basicConfig(level=logging.INFO)
mcp = MCPServer("cafe-contexto",
                instructions="Busca código y documentación relevantes antes de modificar el proyecto.")


@mcp.tool(annotations=ToolAnnotations(read_only_hint=True))
def buscar_codigo(consulta: str, cantidad: int = 4,
                  tipo: Literal["python", "markdown", "sql"] | None = None,
                  modo: Literal["hibrida", "semantica"] = "hibrida") -> list[dict]:
    """Busca por significado en el código y docs del proyecto. Devuelve ruta, líneas y fragmento.

    tipo (opcional): "python" solo código, "markdown" solo documentación, "sql" solo el esquema.
    modo: "hibrida" (por defecto, significado + palabras exactas) o "semantica" (solo embeddings).
    """
    funcion = buscar_hibrido if modo == "hibrida" else buscar
    try:
        return funcion(consulta, n=max(1, min(cantidad, 8)), tipo=tipo)
    except RuntimeError as e:
        raise ToolError(str(e)) from e


if __name__ == "__main__":
    mcp.run()
