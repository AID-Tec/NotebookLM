"""CLI do hub: registro, roteamento e diagnóstico."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import typer

from . import __version__
from .config import STORAGE_PATH, prepare_environment, registry_path
from .engine import open_engine
from .models import HubAnswer, NotebookEntry
from .registry import Registry, RegistryError
from .router import HubRouter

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


def _answer_to_dict(answer: HubAnswer) -> dict[str, Any]:
    return {
        "pergunta": answer.pergunta,
        "destino": answer.destino,
        "respostas": [
            {
                "notebook_id": r.notebook.id,
                "titulo": r.notebook.titulo,
                "papel": r.notebook.papel,
                "resposta": r.resposta,
                "conversa_id": r.conversa_id,
                "citacoes": [
                    {"numero": c.numero, "fonte": c.fonte, "trecho": c.trecho} for c in r.citacoes
                ],
                "erro": r.erro,
            }
            for r in answer.respostas
        ],
    }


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
        typer.echo(json.dumps(_answer_to_dict(resposta), ensure_ascii=False, indent=2))
    else:
        _print_answer(resposta)

    if resposta.falhas:
        raise typer.Exit(code=1)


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

        async def _testar() -> list[Any]:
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
