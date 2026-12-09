"""Pruebas de seguridad del servidor MCP de archivos (ejercicios 3.4 y 3.6)."""
import pytest
from mcp.server.mcpserver.exceptions import ToolError

from mcp_servers import fs_server


@pytest.mark.parametrize("ruta", [
    "../x",
    "docs/../../x",
    "/etc/passwd",
    ".env",
    ".git/config",
    "data/cafe.db",
    "logs/auditoria.jsonl",
])
def test_ruta_segura_bloquea(ruta):
    with pytest.raises(ToolError, match="Acceso denegado"):
        fs_server._ruta_segura(ruta)


def test_ruta_segura_permite_agents():
    assert fs_server._ruta_segura("AGENTS.md") == fs_server.RAIZ / "AGENTS.md"


def test_listar_no_muestra_bloqueados():
    nombres = fs_server.listar_archivos(".")
    assert "AGENTS.md" in nombres
    assert not {".git/", ".venv/", "data/", ".env"} & set(nombres)


def test_contar_lineas():
    esperado = len((fs_server.RAIZ / "AGENTS.md").read_text(encoding="utf-8").splitlines())
    assert fs_server.contar_lineas("AGENTS.md") == esperado


def test_buscar_texto_limita_y_no_entra_en_bloqueados():
    resultados = fs_server.buscar_texto("import")
    assert 0 < len(resultados) <= fs_server.MAX_COINCIDENCIAS
    assert not any(r.startswith((".venv/", "data/", ".git/")) for r in resultados)


# --- guardar_nota: la única herramienta que escribe ---------------------------------------

@pytest.fixture()
def raiz_temporal(tmp_path, monkeypatch):
    (tmp_path / "docs").mkdir()
    monkeypatch.setattr(fs_server, "RAIZ", tmp_path.resolve())
    return tmp_path.resolve()


def test_guardar_nota_ok(raiz_temporal):
    assert "docs/notas/idea-1.md" in fs_server.guardar_nota("idea-1", "hola")
    assert (raiz_temporal / "docs" / "notas" / "idea-1.md").read_text(encoding="utf-8") == "hola"


@pytest.mark.parametrize("nombre", ["../x", "a/b", "Mayus", "", "x" * 41, "nota.md"])
def test_guardar_nota_rechaza_nombres(raiz_temporal, nombre):
    with pytest.raises(ToolError, match="Nombre inválido"):
        fs_server.guardar_nota(nombre, "texto")


def test_guardar_nota_rechaza_texto_largo(raiz_temporal):
    with pytest.raises(ToolError, match="supera"):
        fs_server.guardar_nota("larga", "x" * (fs_server.MAX_NOTA + 1))


def test_guardar_nota_rechaza_directorio_enlazado(raiz_temporal, tmp_path_factory):
    afuera = tmp_path_factory.mktemp("afuera")
    (raiz_temporal / "docs" / "notas").symlink_to(afuera, target_is_directory=True)
    with pytest.raises(ToolError, match="Acceso denegado"):
        fs_server.guardar_nota("fuga", "texto")
    assert not (afuera / "fuga.md").exists()


def test_resource_lista_adr():
    assert "0001-stack.md" in fs_server.lista_adr().splitlines()
