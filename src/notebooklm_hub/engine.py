"""Motor real: adapta o ``notebooklm-py`` ao contrato do hub."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from notebooklm import NotebookLMClient

from .models import Citation, EngineAnswer, NotebookInfo


class NotebookLMEngine:
    def __init__(self, client: NotebookLMClient) -> None:
        self._client = client

    async def list_notebooks(self) -> list[NotebookInfo]:
        itens = await self._client.notebooks.list()
        return [
            NotebookInfo(
                id=item.id,
                titulo=item.title,
                papel=str(getattr(item, "role", "") or "desconhecido"),
            )
            for item in itens
        ]

    async def ask(self, notebook_id: str, pergunta: str) -> EngineAnswer:
        resultado = await self._client.chat.ask(notebook_id, pergunta)
        citacoes = tuple(
            Citation(
                numero=ref.citation_number,
                fonte=ref.source_id,
                trecho=" ".join((ref.cited_text or "").split())[:240],
            )
            for ref in resultado.references
        )
        return EngineAnswer(
            resposta=resultado.answer,
            conversa_id=resultado.conversation_id,
            citacoes=citacoes,
        )


@asynccontextmanager
async def open_engine(storage: str | None = None) -> AsyncIterator[NotebookLMEngine]:
    """Abre uma sessão autenticada reaproveitada por todo o fan-out."""
    async with NotebookLMClient.from_storage(storage) as client:
        yield NotebookLMEngine(client)
