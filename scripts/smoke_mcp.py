"""Cliente MCP de fumaça: sobe o servidor por stdio e chama `catalogo`.

Uso (o token vai por variável de ambiente, nunca por argumento)::

    $env:HUB_API_TOKEN = (Get-Content dados\\hub_api_token.txt -Raw).Trim()
    .\\.venv\\Scripts\\python.exe scripts\\smoke_mcp.py

O teste real usa ``HUB_API_URL`` do ambiente e o token do cofre local.
"""

from __future__ import annotations

import asyncio
import json
import os
import sys
from pathlib import Path

from mcp import ClientSession
from mcp.client.stdio import StdioServerParameters, stdio_client


async def main() -> None:
    raiz = Path(__file__).resolve().parents[1]
    ambiente = {
        chave: valor
        for chave, valor in os.environ.items()
        if chave in {"HUB_API_URL", "HUB_API_TOKEN", "PATH", "SYSTEMROOT", "TEMP", "TMP"}
    }
    parametros = StdioServerParameters(
        command=str(raiz / ".venv" / "Scripts" / "python.exe"),
        args=["-m", "notebooklm_hub.mcp_server"],
        env=ambiente,
        cwd=str(raiz),
    )

    async with stdio_client(parametros) as (leitura, escrita), ClientSession(
        leitura, escrita
    ) as sessao:
        await sessao.initialize()
        ferramentas = await sessao.list_tools()
        print("ferramentas:", [f.name for f in ferramentas.tools])

        resultado = await sessao.call_tool("catalogo", {})
        destino = None
        for bloco in resultado.content:
            texto = getattr(bloco, "text", None)
            if texto:
                dados = json.loads(texto)
                if dados.get("ok") is False:
                    print("erro:", json.dumps(dados, ensure_ascii=False)[:300])
                    sys.exit(1)
                notebooks = dados.get("notebooks") or []
                print(f"catalogo ok: {len(notebooks)} notebook(s)")
                for notebook in notebooks[:3]:
                    print(
                        " -",
                        notebook.get("titulo"),
                        "| destinos:",
                        ", ".join(notebook.get("destinos") or []),
                    )
                    destino = destino or (notebook.get("destinos") or [None])[0]

        if destino:
            resposta = await sessao.call_tool("fontes", {"destino": destino})
            for bloco in resposta.content:
                texto = getattr(bloco, "text", None)
                if texto:
                    dados = json.loads(texto)
                    if dados.get("ok") is False:
                        print("erro em fontes:", json.dumps(dados, ensure_ascii=False)[:300])
                        sys.exit(1)
                    for item in dados.get("notebooks") or []:
                        print(
                            f"fontes ok: {item.get('total')} fonte(s),"
                            f" {item.get('vagas')} vaga(s) em {destino}"
                        )


asyncio.run(main())
