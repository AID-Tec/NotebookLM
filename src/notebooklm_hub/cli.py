"""CLI do hub: registro, roteamento e diagnóstico."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

import typer

from . import __version__
from .config import STORAGE_PATH, prepare_environment, registry_path
from .engine import open_engine
from .ingest import (
    AcaoIngestao,
    PlanoIngestao,
    aplicar,
    carregar_manifesto,
    coletar,
    manifesto_path,
    planejar,
    salvar_manifesto,
    teto_padrao,
)
from .models import HubAnswer, NotebookEntry, NotebookInfo, SourceInfo
from .registry import Registry, RegistryError
from .router import HubRouter


def _utf8_console() -> None:
    """Evita UnicodeEncodeError no console do Windows (cp1252) com emoji na resposta."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            reconfigure(encoding="utf-8", errors="replace")


_utf8_console()

app = typer.Typer(
    no_args_is_help=True,
    add_completion=False,
    help="Roteia perguntas entre notebooks do NotebookLM e devolve respostas citadas.",
)


def _load_registry() -> Registry:
    try:
        return Registry.load(registry_path())
    except RegistryError as exc:
        typer.echo(f"Erro no registro: {exc}", err=True)
        raise typer.Exit(code=1) from exc


def _entry_for(notebook_id: str) -> NotebookEntry:
    registry = _load_registry()
    return registry.by_id(notebook_id) or NotebookEntry(
        id=notebook_id,
        titulo=notebook_id,
        destinos=("avulso",),
        papel="desconhecido",
    )


def _resolve_alvos(destino: str | None, notebook: str | None) -> tuple[NotebookEntry, ...]:
    """Alvos de um comando: um destino (todos os notebooks) ou um notebook."""
    if bool(destino) == bool(notebook):
        typer.echo("Use exatamente um: --destino ou --notebook.", err=True)
        raise typer.Exit(code=2)

    if destino:
        registry = _load_registry()
        alvos = registry.for_destination(destino, limite=len(registry.notebooks) or 1)
        if not alvos:
            typer.echo(f"Nenhum notebook mapeado para o destino '{destino}'.", err=True)
            typer.echo(f"Destinos disponíveis: {', '.join(registry.destinos())}", err=True)
            raise typer.Exit(code=1)
        return alvos

    assert notebook is not None
    return (_entry_for(notebook),)


def _print_answer(answer: HubAnswer) -> None:
    destino = answer.destino or "avulso"
    typer.echo(f"Pergunta: {answer.pergunta}")
    typer.echo(f"Destino: {destino} ({len(answer.respostas)} notebook(s))")

    for resultado in answer.respostas:
        typer.echo("")
        typer.echo(f"== {resultado.notebook.titulo} ({resultado.notebook.id}) ==")
        if resultado.erro:
            typer.echo(f"FALHA: {resultado.erro}", err=True)
            continue
        typer.echo(resultado.resposta.strip())
        if resultado.citacoes:
            typer.echo("")
            typer.echo("Fontes citadas:")
            for citacao in resultado.citacoes:
                trecho = f" — {citacao.trecho}" if citacao.trecho else ""
                typer.echo(f"  [{citacao.numero}] {citacao.fonte}{trecho}")

    if answer.falhas:
        typer.echo("")
        typer.echo(f"Atenção: {len(answer.falhas)} notebook(s) falharam.", err=True)


@app.command("notebooks")
def notebooks(
    destino: str | None = typer.Option(None, "--destino", help="Filtra por destino."),
    online: bool = typer.Option(False, "--online", help="Confere o que a conta enxerga de fato."),
    json_saida: bool = typer.Option(False, "--json", help="Saída em JSON."),
) -> None:
    """Lista os notebooks registrados (e, com --online, os visíveis na conta)."""
    registry = _load_registry()
    entradas = (
        registry.for_destination(destino, limite=len(registry.notebooks) or 1)
        if destino
        else registry.notebooks
    )

    if destino and not entradas:
        typer.echo(f"Nenhum notebook mapeado para o destino '{destino}'.", err=True)
        raise typer.Exit(code=1)

    visiveis: dict[str, str] = {}
    if online:
        prepare_environment()

        async def _listar() -> dict[str, str]:
            async with open_engine() as engine:
                itens = await engine.list_notebooks()
                return {item.id: item.titulo for item in itens}

        visiveis = asyncio.run(_listar())

    if json_saida:
        typer.echo(
            json.dumps(
                {
                    "destino": destino,
                    "notebooks": [
                        {
                            "id": n.id,
                            "titulo": n.titulo,
                            "papel": n.papel,
                            "destinos": list(n.destinos),
                            "tags": list(n.tags),
                            "visivel_na_conta": (n.id in visiveis) if online else None,
                        }
                        for n in entradas
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    for notebook in entradas:
        marca = ""
        if online:
            marca = "  [visível]" if notebook.id in visiveis else "  [NÃO visível]"
        typer.echo(f"{notebook.titulo}  ({notebook.id})")
        typer.echo(f"  papel: {notebook.papel}{marca}")
        typer.echo(f"  destinos: {', '.join(notebook.destinos)}")
        if notebook.tags:
            typer.echo(f"  tags: {', '.join(notebook.tags)}")

    if online:
        fora_do_registro = set(visiveis) - {n.id for n in registry.notebooks}
        if fora_do_registro:
            typer.echo("")
            typer.echo("Visíveis na conta e fora do registro:")
            for notebook_id in sorted(fora_do_registro):
                typer.echo(f"  {visiveis[notebook_id]}  ({notebook_id})")


@app.command("ask")
def ask(
    pergunta: str = typer.Argument(..., help="Pergunta a enviar."),
    destino: str | None = typer.Option(None, "--destino", help="Destino do roteamento."),
    notebook: str | None = typer.Option(None, "--notebook", help="ID de um notebook específico."),
    limite: int = typer.Option(3, "--limite", min=1, max=5, help="Máximo de notebooks no fan-out."),
    json_saida: bool = typer.Option(False, "--json", help="Saída em JSON."),
) -> None:
    """Pergunta a um destino (fan-out) ou a um notebook específico."""
    if bool(destino) == bool(notebook):
        typer.echo("Use exatamente um: --destino ou --notebook.", err=True)
        raise typer.Exit(code=2)

    if destino:
        registry = _load_registry()
        alvos = registry.for_destination(destino, limite=limite)
        if not alvos:
            typer.echo(f"Nenhum notebook mapeado para o destino '{destino}'.", err=True)
            typer.echo(f"Destinos disponíveis: {', '.join(registry.destinos())}", err=True)
            raise typer.Exit(code=1)
    else:
        assert notebook is not None
        alvos = (_entry_for(notebook),)

    prepare_environment()

    async def _executar() -> HubAnswer:
        async with open_engine() as engine:
            return await HubRouter(engine).ask(pergunta, alvos, destino=destino)

    resposta = asyncio.run(_executar())

    if json_saida:
        typer.echo(json.dumps(resposta.to_dict(), ensure_ascii=False, indent=2))
    else:
        _print_answer(resposta)

    if resposta.falhas:
        raise typer.Exit(code=1)


@app.command("sources")
def sources(
    destino: str | None = typer.Option(None, "--destino", help="Destino do roteamento."),
    notebook: str | None = typer.Option(None, "--notebook", help="ID de um notebook específico."),
    json_saida: bool = typer.Option(False, "--json", help="Saída em JSON."),
) -> None:
    """Lista as fontes já presentes e quanto resta até o teto."""
    alvos = _resolve_alvos(destino, notebook)
    teto = teto_padrao()
    prepare_environment()

    async def _listar() -> dict[str, list[SourceInfo]]:
        async with open_engine() as engine:
            return {alvo.id: await engine.list_sources(alvo.id) for alvo in alvos}

    fontes = asyncio.run(_listar())

    if json_saida:
        typer.echo(
            json.dumps(
                {
                    "teto": teto,
                    "notebooks": [
                        {
                            "id": alvo.id,
                            "titulo": alvo.titulo,
                            "total": len(fontes[alvo.id]),
                            "vagas": max(0, teto - len(fontes[alvo.id])),
                            "fontes": [
                                {
                                    "id": fonte.id,
                                    "titulo": fonte.titulo,
                                    "tipo": fonte.tipo,
                                    "status": fonte.status,
                                }
                                for fonte in fontes[alvo.id]
                            ],
                        }
                        for alvo in alvos
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
        return

    for alvo in alvos:
        lista = fontes[alvo.id]
        typer.echo(f"{alvo.titulo}  ({alvo.id})")
        typer.echo(f"  fontes: {len(lista)}/{teto}  (vagas: {max(0, teto - len(lista))})")
        for fonte in lista:
            detalhe = f" [{fonte.tipo}]" if fonte.tipo else ""
            typer.echo(f"  - {fonte.titulo}{detalhe}")
        typer.echo("")


@app.command("ingest")
def ingestar(
    caminhos: list[Path] = typer.Argument(  # noqa: B008 - padrão do Typer
        ..., help="Arquivos ou pastas a enviar."
    ),
    destino: str | None = typer.Option(None, "--destino", help="Destino do roteamento."),
    notebook: str | None = typer.Option(None, "--notebook", help="ID de um notebook específico."),
    teto: int = typer.Option(0, "--teto", min=0, help="Teto de fontes por notebook (0 = padrão)."),
    substituir: bool = typer.Option(
        False, "--substituir", help="Troca a fonte quando o mesmo título mudou de conteúdo."
    ),
    simular: bool = typer.Option(False, "--dry-run", help="Mostra o plano sem enviar nada."),
    timeout: float = typer.Option(
        300.0, "--timeout", min=10.0, help="Espera por fonte pronta, em segundos."
    ),
    json_saida: bool = typer.Option(False, "--json", help="Saída em JSON."),
) -> None:
    """Envia documentos distribuindo entre os notebooks do destino, sem duplicar."""
    alvos = _resolve_alvos(destino, notebook)
    limite = teto or teto_padrao()
    arquivos, ignorados = coletar(caminhos)

    for caminho, motivo in ignorados:
        typer.echo(f"ignorado: {caminho} — {motivo}", err=True)

    if not arquivos:
        typer.echo("Nada para enviar.", err=True)
        raise typer.Exit(code=1)

    prepare_environment()

    async def _planejar() -> PlanoIngestao:
        async with open_engine() as engine:
            fontes = {alvo.id: await engine.list_sources(alvo.id) for alvo in alvos}
            return planejar(
                arquivos,
                alvos,
                fontes,
                carregar_manifesto(),
                teto=limite,
                substituir=substituir,
            )

    plano = asyncio.run(_planejar())

    if not simular:
        manifesto = carregar_manifesto()
        destino_manifesto = manifesto_path()

        def _persistir(dados: dict[str, object]) -> None:
            salvar_manifesto(destino_manifesto, dados)

        async def _aplicar():
            async with open_engine() as engine:
                return await aplicar(
                    plano, engine, manifesto, _persistir, timeout=timeout
                )

        resultados = asyncio.run(_aplicar())
    else:
        resultados = []

    if json_saida:
        typer.echo(
            json.dumps(
                {
                    "teto": plano.teto,
                    "simulado": simular,
                    "acoes": [
                        {
                            "arquivo": str(acao.arquivo.caminho),
                            "notebook": acao.notebook.id,
                            "tipo": acao.tipo,
                            "motivo": acao.motivo,
                            "fonte_id": acao.fonte_id,
                        }
                        for acao in plano.acoes
                    ],
                    "resultados": [
                        {
                            "arquivo": str(r.acao.arquivo.caminho),
                            "ok": r.ok,
                            "fonte_id": r.fonte_id,
                            "erro": r.erro,
                        }
                        for r in resultados
                    ],
                },
                ensure_ascii=False,
                indent=2,
            )
        )
    else:
        _print_plano(plano, resultados, simular=simular)

    falhas = [r for r in resultados if not r.ok] if not simular else []
    conflitos = [a for a in plano.acoes if a.tipo == "conflito"]
    if falhas or conflitos:
        raise typer.Exit(code=1)


def _print_plano(plano: PlanoIngestao, resultados: list, *, simular: bool) -> None:
    erros = {r.acao.arquivo.caminho: r.erro for r in resultados if not r.ok}
    rotulos = {
        "enviar": "ENVIAR    ",
        "existente": "EXISTENTE ",
        "substituir": "SUBSTITUIR",
        "conflito": "CONFLITO  ",
        "limite": "LIMITE    ",
    }
    typer.echo(f"Teto: {plano.teto} fontes por notebook")
    typer.echo("")
    for acao in plano.acoes:
        _print_acao(acao, rotulos[acao.tipo], erros.get(acao.arquivo.caminho))

    enviados = sum(1 for r in resultados if r.ok)
    typer.echo("")
    if simular:
        typer.echo(
            f"Simulação: {len(plano.envios)} envio(s) previsto(s), nada foi alterado (--dry-run)."
        )
    else:
        typer.echo(f"Enviados: {enviados}/{len(plano.envios)}")
        if len(erros) > 0:
            typer.echo(f"Falhas: {len(erros)}", err=True)


def _print_acao(acao: AcaoIngestao, rotulo: str, erro: str | None) -> None:
    nome = acao.arquivo.caminho.name
    if acao.tipo in ("enviar", "substituir"):
        typer.echo(f"  {rotulo} {nome} -> {acao.notebook.titulo}")
    else:
        typer.echo(f"  {rotulo} {nome} -> {acao.motivo}")
    if erro:
        typer.echo(f"             FALHOU: {erro}", err=True)


@app.command("mcp")
def mcp(
    listar: bool = typer.Option(False, "--listar", help="Lista as ferramentas e sai."),
) -> None:
    """Sobe o servidor MCP por stdio, para agentes consultarem o hub."""
    from . import mcp_server

    if listar:
        ferramentas = asyncio.run(mcp_server.servidor.list_tools())
        for ferramenta in ferramentas:
            primeira = (ferramenta.description or "").splitlines()[0]
            campos = ", ".join(
                (getattr(ferramenta, "input_schema", None) or {}).get("properties", {})
            )
            typer.echo(f"{ferramenta.name}: {primeira}")
            if campos:
                typer.echo(f"  campos: {campos}")
        return

    typer.echo(
        "MCP no ar (stdio). O cliente precisa de HUB_API_URL e HUB_API_TOKEN.", err=True
    )
    mcp_server.servidor.run()


@app.command("doctor")
def doctor(
    online: bool = typer.Option(False, "--online", help="Testa a conta de verdade (rede)."),
) -> None:
    """Confere registro, credencial local e, opcionalmente, a conta."""
    ok = True
    try:
        registry = _load_registry()
        typer.echo(f"Registro: {registry_path()}")
        typer.echo(f"  notebooks: {len(registry.notebooks)}")
        typer.echo(f"  destinos: {', '.join(registry.destinos()) or 'nenhum'}")
    except typer.Exit:
        ok = False

    typer.echo(f"Credencial: {STORAGE_PATH}")
    if STORAGE_PATH.is_file():
        typer.echo("  storage_state.json: presente")
    else:
        typer.echo("  storage_state.json: AUSENTE (rode Login.bat)", err=True)
        ok = False

    if online:
        prepare_environment()

        async def _testar() -> list[NotebookInfo]:
            async with open_engine() as engine:
                return await engine.list_notebooks()

        try:
            visiveis = asyncio.run(_testar())
        except Exception as exc:  # diagnóstico precisa mostrar a falha, não sumir
            typer.echo(f"Conta: FALHOU ({type(exc).__name__}: {exc})", err=True)
            ok = False
        else:
            typer.echo(f"Conta: ok — {len(visiveis)} notebook(s) visível(is)")

    typer.echo(f"Versão: {__version__}")
    if not ok:
        raise typer.Exit(code=1)
