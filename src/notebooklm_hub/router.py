"""Roteamento de perguntas entre notebooks, com isolamento de falhas."""

from __future__ import annotations

import asyncio
from typing import Protocol

from .models import EngineAnswer, HubAnswer, NotebookAnswer, NotebookEntry


class Engine(Protocol):
    """Contrato mínimo do motor: uma pergunta, uma resposta citada."""

    async def ask(self, notebook_id: str, pergunta: str) -> EngineAnswer: ...


class HubRouter:
    """Resolve destino -> notebooks e consulta todos em paralelo (fan-out)."""

    def __init__(self, engine: Engine) -> None:
        self._engine = engine

    async def ask(
        self,
        pergunta: str,
        notebooks: tuple[NotebookEntry, ...],
        destino: str | None = None,
    ) -> HubAnswer:
        pergunta = pergunta.strip()
        if not pergunta:
            raise ValueError("pergunta vazia")
        if not notebooks:
            raise ValueError("nenhum notebook mapeado para o destino")

        respostas = await asyncio.gather(
            *(self._ask_one(notebook, pergunta) for notebook in notebooks)
        )
        return HubAnswer(pergunta=pergunta, destino=destino, respostas=tuple(respostas))

    async def _ask_one(self, notebook: NotebookEntry, pergunta: str) -> NotebookAnswer:
        try:
            resultado = await self._engine.ask(notebook.id, pergunta)
        except Exception as exc:  # o hub não derruba a resposta inteira por um notebook
            return NotebookAnswer(
                notebook=notebook,
                resposta="",
                conversa_id="",
                erro=f"{type(exc).__name__}: {exc}",
            )
        return NotebookAnswer(
            notebook=notebook,
            resposta=resultado.resposta,
            conversa_id=resultado.conversa_id,
            citacoes=resultado.citacoes,
        )
