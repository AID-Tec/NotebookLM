"""Servidor MCP do hub: ferramentas para agentes externos.

O servidor fala com a **API HTTP** do hub, nunca com o Google. Assim qualquer
agente no PC usa o hub sem tocar na credencial do NotebookLM, que fica só na
nuvem. Configure ``HUB_API_URL`` e ``HUB_API_TOKEN`` no ambiente do cliente MCP.
"""

from __future__ import annotations

import os
from pathlib import Path

import httpx
from mcp.server.mcpserver import MCPServer

from .config import DADOS
from .ingest import EXTENSOES_SUPORTADAS, coletar

URL_PADRAO = "https://notebooklm-hub-production.up.railway.app"
LIMITE_ENVIO = 60 * 1024 * 1024
TIMEOUT = httpx.Timeout(300.0, connect=30.0)

servidor = MCPServer(
    name="notebooklm-hub",
    title="NotebookLM Hub",
    version="0.1.0",
    instructions=(
        "Consulta notebooks do NotebookLM por destino regulatório/temático e "
        "devolve respostas com citações. Use 'catalogo' para ver os destinos, "
        "'consultar' para perguntar e 'fontes' para conferir o acervo."
    ),
)


def _token() -> str:
    """Token da API: ambiente primeiro; no PC, cai no cofre local."""
    direto = os.environ.get("HUB_API_TOKEN", "").strip()
    if direto:
        return direto
    try:
        return (DADOS / "hub_api_token.txt").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def _cliente() -> httpx.Client:
    url = os.environ.get("HUB_API_URL", URL_PADRAO).rstrip("/")
    token = _token()
    if not token:
        raise RuntimeError(
            "HUB_API_TOKEN não configurado e dados/hub_api_token.txt ausente"
        )
    return httpx.Client(base_url=url, headers={"x-hub-token": token}, timeout=TIMEOUT)


def _requisitar(metodo: str, caminho: str, **kwargs: object) -> dict[str, object]:
    try:
        cliente = _cliente()
    except RuntimeError as exc:
        return {"ok": False, "erro": str(exc)}

    try:
        with cliente:
            resposta = cliente.request(metodo, caminho, **kwargs)
    except httpx.HTTPError as exc:
        return {"ok": False, "erro": f"falha de rede: {exc}"}

    try:
        corpo = resposta.json()
    except ValueError:
        corpo = {"texto": resposta.text[:800]}

    if resposta.status_code >= 400:
        return {"ok": False, "status": resposta.status_code, "erro": corpo}
    if isinstance(corpo, dict):
        return {"ok": True, **corpo}
    return {"ok": True, "dados": corpo}


@servidor.tool()
def catalogo(destino: str | None = None) -> dict[str, object]:
    """Lista os notebooks registrados, seus papéis e destinos (mapa M:N)."""
    parametros = {"destino": destino} if destino else None
    return _requisitar("GET", "/notebooks", params=parametros)


@servidor.tool()
def consultar(
    pergunta: str,
    destino: str | None = None,
    notebook: str | None = None,
    limite: int = 3,
) -> dict[str, object]:
    """Pergunta a um destino (fan-out) ou a um notebook e devolve citações.

    Use exatamente um entre ``destino`` e ``notebook``. ``limite`` controla
    quantos notebooks do destino respondem (1 a 5).
    """
    if bool(destino) == bool(notebook):
        return {"ok": False, "erro": "use exatamente um: destino ou notebook"}
    corpo: dict[str, object] = {"pergunta": pergunta, "limite": limite}
    if destino:
        corpo["destino"] = destino
    if notebook:
        corpo["notebook"] = notebook
    return _requisitar("POST", "/ask", json=corpo)


@servidor.tool()
def fontes(
    destino: str | None = None,
    notebook: str | None = None,
) -> dict[str, object]:
    """Lista as fontes já presentes e quantas vagas restam até o teto configurado."""
    if bool(destino) == bool(notebook):
        return {"ok": False, "erro": "use exatamente um: destino ou notebook"}
    parametros = {"destino": destino} if destino else {"notebook": notebook}
    return _requisitar("GET", "/sources", params=parametros)


@servidor.tool()
def ingerir(
    caminhos: list[str],
    destino: str | None = None,
    notebook: str | None = None,
    substituir: bool = False,
    simular: bool = False,
) -> dict[str, object]:
    """Envia arquivos ou pastas locais para o notebook do destino.

    Aceita .pdf .txt .md .markdown .docx .epub .csv .pptx. ``simular=True``
    mostra o plano sem enviar. ``substituir=True`` troca a fonte quando o mesmo
    título mudou de conteúdo.
    """
    if bool(destino) == bool(notebook):
        return {"ok": False, "erro": "use exatamente um: destino ou notebook"}

    locais, ignorados = coletar([Path(caminho) for caminho in caminhos])
    if not locais:
        return {
            "ok": False,
            "erro": "nenhum arquivo com extensão suportada",
            "extensoes": sorted(EXTENSOES_SUPORTADAS),
            "ignorados": [{"arquivo": str(c), "motivo": m} for c, m in ignorados],
        }

    arquivos: list[tuple[str, tuple[str, bytes, str]]] = []
    total = 0
    for local in locais:
        try:
            conteudo = local.caminho.read_bytes()
        except OSError as exc:
            return {"ok": False, "erro": f"falha ao ler {local.caminho}: {exc}"}
        total += len(conteudo)
        if total > LIMITE_ENVIO:
            return {"ok": False, "erro": "lote acima do limite de 60 MB"}
        arquivos.append(("arquivos", (local.titulo, conteudo, "application/octet-stream")))

    dados: dict[str, str] = {
        "substituir": str(substituir).lower(),
        "simular": str(simular).lower(),
    }
    if destino:
        dados["destino"] = destino
    if notebook:
        dados["notebook"] = notebook

    resultado = _requisitar("POST", "/ingest", files=arquivos, data=dados)
    if ignorados:
        resultado["ignorados"] = [
            {"arquivo": str(c), "motivo": m} for c, m in ignorados
        ]
    return resultado


def main() -> None:
    """Sobe o servidor no transporte padrão (stdio), pronto para o cliente MCP."""
    servidor.run()


if __name__ == "__main__":  # pragma: no cover - execução direta
    main()
